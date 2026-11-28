from dataclasses import replace
import numpy as np
import pytest
from screeninterval.playback_features.service import screening_signal_row,screening_learn_geometry,screening_as_matrix,screening_support_check,screening_feature_facts,screening_FEATURE_NAMES,screening_to_standard


def test_zero_spread_is_well_defined(session):
    # TRAP-32
    screening_position=screening_signal_row(session.replay.fit.booked[0])
    screening_shape=screening_learn_geometry([screening_position]*15)
    assert tuple(screening_shape.scales)==(1.,)*8
    assert set(screening_shape.constant)==set(screening_FEATURE_NAMES)
    assert np.array_equal(screening_to_standard(screening_position.number,screening_shape), np.zeros(8))


def test_domain_signals_attach_numeric_evidence(session):
    ticket=session.replay.live[0]
    signal=screening_signal_row(ticket)
    screening_facts=screening_feature_facts(ticket.readings)
    assert len(signal.number)==8 and len(screening_facts)==4
    assert [screening_fact['raw'] for screening_fact in screening_facts]==list(ticket.readings)
    assert screening_facts[0]['derived']==round(signal.number[4],5)


def test_ood_can_veto_a_high_point_forecast(session):
    # TRAP-44
    signal=screening_signal_row(replace(session.replay.live[0],readings=(1e3,)*4))
    report=screening_support_check(signal,session.geometry,{signal.area})
    assert 'OUTSIDE_READING_ENVELOPE' in report.reasons
    assert report.novelty>4.2
    assert screening_FEATURE_NAMES[0] in report.contributing


def test_no_training_peek_into_candidates(session):
    screening_fit=[screening_signal_row(row) for row in session.replay.fit.booked]
    assert screening_learn_geometry(screening_fit)==session.geometry
    screening_extended=screening_learn_geometry(screening_fit+[replace(screening_fit[0],number=(9000.,)*8)]*len(screening_fit))
    assert screening_extended.centers!=session.geometry.centers


def test_unknown_area_requires_review(session):
    row=screening_signal_row(session.replay.live[0])
    screening_result=screening_support_check(row,session.geometry,set())
    assert not screening_result.accepted and 'AREA_WITHOUT_HISTORY' in screening_result.reasons


def test_empty_and_nonfinite_matrix_rejected(session):
    with pytest.raises(ValueError,match='非空'):
        screening_as_matrix([])
    row=screening_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='非有限'):
        screening_as_matrix([replace(row,number=(float('nan'),)*8)])


def test_physical_probe_updates_dependent_features(session):
    from screeninterval.playback_features.service import screening_perturbation_paths
    ticket=session.replay.live[0]
    screening_details=screening_perturbation_paths(ticket,session.geometry)
    assert len(screening_details)==4
    assert tuple(row['original'] for row in screening_details)==ticket.readings
    for screening_index,screening_check in enumerate(screening_details):
        assert screening_check['upper_input'][screening_index]>screening_check['lower_input'][screening_index]
        assert screening_check['field'] in screening_check['affected']
        assert screening_check['span_movement']>0
    assert any(len(row['affected'])>1 for row in screening_details)


def test_perturbation_reads_physical_lower_bound(session):
    from screeninterval.playback_features.service import screening_perturbation_paths
    screening_original=session.replay.live[0]
    screening_at_zero=replace(screening_original,readings=(0.,*screening_original.readings[1:]))
    screening_first=screening_perturbation_paths(screening_at_zero,session.geometry)[0]
    assert screening_first['low']==0.
    assert screening_first['low']==screening_first['original']<screening_first['high']
    assert screening_first['lower_input']==screening_signal_row(screening_at_zero).number


def test_quality_flags_shift_without_refitting(session):
    from screeninterval.playback_features.service import screening_feature_quality
    screening_roster=list(session.training)
    screening_standard=screening_feature_quality(screening_roster,session.geometry)
    screening_addition=replace(screening_roster[0],number=(1000.,)*8)
    screening_modified=screening_feature_quality(screening_roster+[screening_addition],session.geometry)
    assert all(screening_new['max_robust_distance']>screening_prior['max_robust_distance'] for screening_new,screening_prior in zip(screening_modified,screening_standard,strict=True))
    assert [row['feature'] for row in screening_standard]==list(screening_FEATURE_NAMES)
