from dataclasses import replace
import numpy as np
import pytest
from screeninterval.recovery_curve.service import screening_fit,screening_paired,screening_local_sensitivity
from screeninterval.recovery_curve.diagnosis import screening_stable_slice,screening_error_band
from screeninterval.playback_features.service import screening_signal_row


def test_batch_and_singleton_agree(session):
    # TRAP-53
    screening_result=screening_stable_slice(session.model,list(session.live_signals.values())[::2])
    assert screening_result['passed'] and screening_result['samples']>=10


def test_shape_validation_rejects_ragged_projection(session):
    with pytest.raises(ValueError,match='列数'):
        session.model.batch(np.ones((7,4)))
    with pytest.raises(ValueError,match='非有限'):
        session.model.batch(np.full((7,8), np.inf))
    assert session.model.batch(np.empty((0,8))).shape==(0,)


def test_model_parameter_signature_has_no_holdout(session):
    screening_matured=tuple(screening_signal_row(row) for row in session.replay.fit.booked)
    assert screening_fit(screening_matured).describe()==session.model.describe()
    screening_modified=replace(screening_matured[0],target=1.-screening_matured[0].target if session.model.classification else screening_matured[0].target+4)
    assert screening_fit((screening_modified,)+screening_matured[1:]).parameters['fit_sha256']!=session.model.parameters['fit_sha256']


def test_duplicate_fit_cannot_silently_change_weight(session):
    row=screening_signal_row(session.replay.fit.booked[0])
    with pytest.raises(ValueError,match='重复'):
        screening_fit([row]*13)


def test_sensitivity_matches_independent_probe(session):
    ticket=next(iter(session.live_signals.values()))
    screening_base=session.model.predict(ticket.number)
    screening_facts=screening_local_sensitivity(session.model,ticket)
    screening_revised=list(ticket.number)
    screening_revised[0]+=.04
    assert screening_facts[0]['difference']==pytest.approx(session.model.predict(screening_revised)-screening_base,abs=1e-8)
    assert len(screening_facts)==8


def test_training_error_summary_matches_paired_projection(session):
    rows=tuple(screening_signal_row(row) for row in session.replay.fit.booked)
    screening_actual=screening_error_band(session.model,rows)
    screening_comparison=[abs(screening_estimate-row.target) for screening_estimate,row in screening_paired(session.model,rows) if not row.censored]
    assert screening_actual['count']==len(screening_comparison)
    assert screening_actual['maximum']==max(screening_comparison)


def test_grouped_effects_match_raw_training(session):
    from screeninterval.recovery_curve.service import screening_grouped_fit_effects
    screening_groups=screening_grouped_fit_effects(session.model,session.training)
    expected=sum(not screening_record.censored for screening_record in session.training)
    assert sum(screening_group['votes'] for screening_group in screening_groups)==expected
    for screening_group in screening_groups:
        assert screening_group['prediction_min']<=screening_group['prediction_max']
        assert screening_group['underestimate_count']+screening_group['overestimate_count']<=screening_group['votes']


def test_physical_bounds_equal_direct_scoring(session):
    from screeninterval.recovery_curve.service import screening_measurement_uncertainty
    from screeninterval.playback_features.service import screening_perturbation_paths
    screening_paths=screening_perturbation_paths(session.replay.live[0],session.geometry)
    screening_reported=screening_measurement_uncertainty(session.model,screening_paths)
    for screening_item,expected in zip(screening_reported,screening_paths,strict=True):
        screening_estimate=session.model.predict(expected['upper_input'])
        assert screening_item['forecast_at_high']==pytest.approx(screening_estimate,abs=1e-8)
        assert screening_item['forecast_at_high']-screening_item['forecast_at_low']==screening_item['marginal_difference']
    assert not screening_measurement_uncertainty(session.model,[])


def test_attribution_shares_reconcile(session):
    from screeninterval.recovery_curve.service import screening_attribution_breakdown
    row=next(iter(session.live_signals.values()))
    screening_facts=screening_attribution_breakdown(session.model,row)
    screening_magnitudes=[abs(screening_item['difference']) for screening_item in screening_facts]
    assert screening_magnitudes==sorted(screening_magnitudes,reverse=True)
    expected=1 if any(screening_magnitudes) else 0
    assert sum(row['share'] for row in screening_facts)==pytest.approx(expected)
