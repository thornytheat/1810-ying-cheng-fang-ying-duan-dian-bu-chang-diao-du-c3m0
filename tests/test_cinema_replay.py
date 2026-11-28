from dataclasses import replace
import numpy as np
import pytest
from screeninterval.cinema_replay.service import screening_calibrate,screening_evaluate,screening_average_precision,screening_benchmark,screening_residual_radius
from screeninterval.cinema_replay.calibration import screening_stable_probability


def test_empty_calibration_signals_manual_review(session):
    screening_rule=screening_calibrate([],session.model.classification)
    assert screening_rule.status=='NO_LABELS' and screening_rule.count==0
    screening_result=screening_evaluate([],screening_rule,0.,session.model.classification)
    assert screening_result.model is None and screening_result.baseline is None and screening_result.count==0


def test_class_prior_never_explodes():
    # TRAP-43
    assert screening_average_precision([(.9,0),(.2,0)]) is None
    assert screening_average_precision([(.9,1),(.2,0)])==1.
    assert screening_average_precision([(.9,1),(.9,0)])==.5


def test_probability_extremes_against_reference():
    values=screening_stable_probability([-500.,0.,500.])
    assert np.isfinite(values).all()
    assert values[0]==pytest.approx(7.124576406741286e-218,rel=1e-12,abs=0.)
    assert values[1:].tolist()==[.5,1.]


def test_quantile_rank_preserves_ties():
    assert screening_residual_radius([3,1,7,2,2])==7.
    assert screening_residual_radius([.5])==.5
    assert screening_residual_radius([])==0.


def test_benchmark_uses_median_or_probability():
    assert screening_benchmark([1,1,100],False)==1
    assert screening_benchmark([0,1,1],True)==pytest.approx(2/3)
    with pytest.raises(ValueError,match='成熟'):
        screening_benchmark([],False)


def test_audit_compares_same_eligible_people(session):
    row=session.validation.public()
    assert row['count']>25
    assert row['model']>=0 and row['baseline']>0
    assert sum(screening_group['n'] for screening_group in row['strata'])==row['count']
    assert sum(screening_group['covered'] for screening_group in row['strata'])==row['covered']


def test_censoring_excludes_truth_from_audit(session):
    screening_anchor=next(iter(session.live_signals.values()))
    screening_pair=[(.9,replace(screening_anchor,target=1.,censored=True))]
    assert screening_evaluate(screening_pair,session.calibration,.5,session.model.classification).count==0


def test_residual_bias_respects_cutoff_and_censor(session):
    from screeninterval.cinema_replay.service import screening_audit_residuals
    screening_anchor=next(iter(session.live_signals.values()))
    screening_known=replace(screening_anchor,target=.8,censored=False)
    pairs=[(.5,screening_known),(.9,replace(screening_known,censored=True))]
    report=screening_audit_residuals(pairs,session.calibration)
    assert report['bias']==session.calibration.apply(.5)-.8
    assert report['bands'][0]['observed']==1
    assert report['coverage'] in (0.,1.)


def test_reliability_bins_preserve_octet_counts(session):
    from screeninterval.cinema_replay.service import screening_reliability_points
    screening_anchor=next(iter(session.live_signals.values()))
    screening_given=[(p,replace(screening_anchor,target=float(i%2))) for i,p in enumerate([0.,.08,.19,.2,.5,.73,.95,1.])]
    screening_output=screening_reliability_points(screening_given,session.calibration)
    if session.model.classification:
        assert sum(x['n'] for x in screening_output)==len(screening_given)
        assert screening_output[-1]['bounds']==[.8,1.]
        assert all(screening_item['predicted'] is None for screening_item in screening_output if screening_item['n']==0)
    else:
        assert screening_output==[]


def test_threshold_grid_scores_instead_of_guessing(session):
    from screeninterval.cinema_replay.service import screening_choose_operating_threshold
    screening_anchor=next(iter(session.live_signals.values()))
    screening_measured=[(.1,replace(screening_anchor,target=0.)),(.7,replace(screening_anchor,target=1.))]
    with pytest.raises(ValueError,match='正'):
        screening_choose_operating_threshold(screening_measured,session.calibration,missed_cost=0)
    screening_result=screening_choose_operating_threshold(screening_measured,session.calibration)
    if session.model.classification:
        screening_best=screening_result['minimum']
        assert screening_best['dispatch_loss']==min(screening_item['dispatch_loss'] for screening_item in screening_result['grid'])
    else:
        assert screening_result is None


def test_area_interval_narrower_than_global_when_area_tight(session):
    from screeninterval.cinema_replay.calibration import screening_area_intervals
    from screeninterval.recovery_curve.service import screening_paired
    screening_pairs=screening_paired(session.model,session.calibration_rows)
    screening_rules={rule.area:rule for rule in screening_area_intervals(
        screening_pairs,session.calibration,('巨幕厅','城景厅','家庭厅'))}
    assert all(rule.status=='VALIDATED' and rule.source=='AREA' for rule in screening_rules.values())
    # 城景厅 residual spread is narrower than the pooled width, so its interval is tighter.
    assert screening_rules['城景厅'].radius<session.calibration.radius
    assert screening_rules['巨幕厅'].radius>session.calibration.radius


def test_area_interval_falls_back_and_flags_low_support(session):
    from screeninterval.cinema_replay.calibration import screening_area_intervals
    screening_anchor=next(iter(session.calibration_rows))
    screening_pairs=[(1.,replace(screening_anchor,area='家庭厅',target=12.))]
    screening_rules={rule.area:rule for rule in screening_area_intervals(
        screening_pairs,session.calibration,('巨幕厅','城景厅','家庭厅'))}
    assert screening_rules['家庭厅'].status=='LOW_SUPPORT'
    assert screening_rules['家庭厅'].radius==session.calibration.radius
    assert screening_rules['巨幕厅'].status=='NO_LABELS'


def test_area_interval_widens_for_habitual_long_stoppage(session):
    from screeninterval.cinema_replay.calibration import screening_area_intervals
    screening_anchor=next(iter(session.calibration_rows))
    screening_pairs=[(10.,replace(screening_anchor,area='城景厅',target=11.+i,censored=False)) for i in range(8)]
    screening_pairs.append((10.,replace(screening_anchor,area='城景厅',target=45.,censored=True)))
    screening_rule=next(rule for rule in screening_area_intervals(
        screening_pairs,session.calibration,('城景厅',)))
    assert screening_rule.radius>=45.-session.calibration.apply(10.)-1e-9


def test_holdout_censored_beyond_upper_is_missed(session):
    from screeninterval.cinema_replay.service import screening_audit_intervals
    screening_anchor=next(iter(session.live_signals.values()))
    screening_intervals=session.intervals
    screening_rule=next(rule for rule in screening_intervals if rule.area==screening_anchor.area)
    screening_cut=screening_rule.radius
    screening_pairs=[(.0,replace(screening_anchor,target=screening_cut+1.,censored=True)),
                     (.0,replace(screening_anchor,target=screening_cut-.5,censored=True)),
                     (.0,replace(screening_anchor,target=session.calibration.apply(.0),censored=False))]
    screening_result=screening_audit_intervals(screening_pairs,session.calibration,screening_intervals,session.model.classification)
    assert screening_result.covered==1
    assert screening_result.missed==1
    assert screening_result.unknown==1
    assert screening_result.coverage==pytest.approx(.5) and not screening_result.compliant


def test_post_cutoff_revision_cannot_move_area_intervals(session):
    from datetime import timedelta
    from dataclasses import replace as copy
    from screeninterval.booth_history.service import screening_for_decision
    from screeninterval.cinema_replay.calibration import screening_area_intervals
    from screeninterval.recovery_curve.service import screening_paired
    from screeninterval.playback_features.service import screening_signal_row
    screening_areas=('巨幕厅','城景厅','家庭厅')
    screening_original=next(row for row in session.replay.calibration.booked)
    screening_late=copy(screening_original,revision=screening_original.revision+9,
                        received=session.clock.calibration_end+timedelta(days=2),outcome=screening_original.outcome+400.)
    screening_second=screening_for_decision(session.source.rows+(screening_late,),session.clock)
    screening_base=screening_area_intervals(screening_paired(session.model,session.calibration_rows),
                                            session.calibration,screening_areas)
    screening_late_rows=tuple(screening_signal_row(row) for row in screening_second.calibration.booked)
    screening_shifted=screening_area_intervals(screening_paired(session.model,screening_late_rows),
                                               session.calibration,screening_areas)
    assert tuple(rule.radius for rule in screening_shifted)==tuple(rule.radius for rule in screening_base)


