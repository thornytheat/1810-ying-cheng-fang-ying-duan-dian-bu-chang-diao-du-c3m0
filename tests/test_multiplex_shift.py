import math
from screeninterval.multiplex_shift.service import screening_fit_breaks,screening_hist_counts,screening_psi,screening_watch,screening_largest_contributors
from screeninterval.playback_features.service import screening_signal_row


def test_constant_baseline_keeps_off_center_buckets():
    reference=[12.]*20
    cuts=screening_fit_breaks(reference)
    assert len(cuts)==2
    assert screening_hist_counts(reference,cuts).tolist()==[0,20,0]
    assert screening_hist_counts([11.,12.,15.],cuts).tolist()==[1,1,1]


def test_psi_empty_live_is_defined():
    assert screening_psi([0,15,5],[0,0,0])==0
    assert screening_psi([0,15,5],[0,15,5])==0


def test_psi_compares_known_distribution():
    expected=(8.5/10-1.5/10)*math.log(8.5/1.5)+(1.5/10-8.5/10)*math.log(1.5/8.5)
    assert math.isclose(screening_psi([1,8],[8,1]),expected)


def test_area_totals_are_reconciled(session):
    report=session.shift.public()
    assert sum(row['current'] for row in report['areas'])==report['live_count']
    assert sum(row['outside'] for row in report['areas'])==report['outside']
    assert all(sum(screening_entry['current_buckets'])==report['live_count'] for screening_entry in report['features'])


def test_missing_live_batch_does_not_raise_alarm(session):
    reference=[screening_signal_row(row) for row in session.replay.fit.booked]
    screening_empty=screening_watch(reference,(),session.geometry)
    assert screening_empty.level=='EMPTY' and screening_empty.reviewed==0
    assert all(value.divergence==0 for value in screening_empty.features)


def test_report_preserves_training_fences(session):
    reference=[screening_signal_row(row) for row in session.replay.fit.booked]
    screening_empty=screening_watch(reference,(),session.geometry)
    screening_full=screening_largest_contributors(session.shift,take=8)
    screening_limits={screening_entry.column:screening_entry.cuts for screening_entry in screening_empty.features}
    assert all(tuple(screening_entry['cuts'])==screening_limits[screening_entry['feature']] for screening_entry in screening_full)


def test_area_drill_down_preserves_only_same_work_area(session):
    from screeninterval.multiplex_shift.service import screening_conditional_population
    reference=session.training
    live=tuple(session.live_signals.values())
    report=screening_conditional_population(session.shift,reference,live)
    assert sum(row['source'] for row in report)==len(reference)
    assert sum(row['present'] for row in report)==len(live)
    for screening_subset in report:
        assert len(screening_subset['variables'])==8
        for screening_variable in screening_subset['variables']:
            assert screening_variable['excess']==screening_variable['conditional_psi']-screening_variable['global_psi']


def test_composition_variation_has_exact_limit(session):
    from screeninterval.multiplex_shift.service import screening_isolate_mix
    screening_full=session.training
    screening_left=screening_full[0].area
    screening_first=[screening_part for screening_part in screening_full if screening_part.area==screening_left]
    screening_rest=[screening_part for screening_part in screening_full if screening_part.area!=screening_left]
    assert screening_isolate_mix(screening_first,screening_rest)['balance']>0.999
    assert screening_isolate_mix(screening_first,screening_first)['balance']==0.
    assert screening_isolate_mix(screening_first,[])['focus'] is None


def test_reason_counters_match_ood_gate(session):
    from screeninterval.multiplex_shift.service import screening_paired_historical_reasons
    live=tuple(session.live_signals.values())
    values=screening_paired_historical_reasons(live,session.geometry,session.training)
    expected=session.shift.abnormal
    assert values['items']==len(live) and values['review']==expected
    assert values['furthest']>1
    assert sum(values['reasons'].values())>=expected
