from dataclasses import replace
from datetime import timedelta
from screeninterval.booth_history.service import screening_for_decision, screening_revision_chain,screening_embargo_audit
from screeninterval.booth_history.timeline import screening_visible_versions


def test_future_correction_cannot_reach_training(session):
    # TRAP-42
    screening_original=session.replay.fit.booked[0]
    screening_future=replace(screening_original,revision=99,received=session.clock.scored+timedelta(days=1),outcome=999.)
    screening_second=screening_for_decision(session.source.rows+(screening_future,),session.clock)
    assert screening_second.fit.booked==session.replay.fit.booked
    assert screening_second.calibration.booked==session.replay.calibration.booked
    assert screening_second.audit.booked==session.replay.audit.booked


def test_windows_never_share_an_identity(session):
    screening_groups=[session.replay.fit.row_keys(),session.replay.calibration.row_keys(),session.replay.audit.row_keys()]
    assert all(screening_groups[i].isdisjoint(screening_groups[j]) for i in range(len(screening_groups)) for j in range(i+1,len(screening_groups)))
    assert sum(map(len,screening_groups))==screening_embargo_audit(session.replay)['eligible']


def test_late_delivery_retained_in_report(session):
    screening_delays=[screening_reason for window in (session.replay.fit,session.replay.calibration,session.replay.audit) for _,screening_reason in window.excluded]
    assert 'LATE_DELIVERY' in screening_delays
    assert 'EMBARGO' in screening_delays
    assert 'LABEL_NOT_MATURE' in screening_delays


def test_revision_chain_marks_future_unavailable(session):
    screening_original=next(row for row in session.replay.live if row.revision>1)
    screening_history=screening_revision_chain(session.source.rows,screening_original.reference,session.clock.scored)
    assert [row['state'] for row in screening_history]==['已替代','使用中','未到达']
    assert screening_history[1]['revision']==screening_original.revision


def test_order_of_delivery_does_not_change_replay(session):
    screening_reversed_replay=screening_for_decision(reversed(session.source.rows),session.clock)
    assert screening_reversed_replay.fit.booked==session.replay.fit.booked
    assert screening_reversed_replay.live==session.replay.live


def test_event_and_receipt_must_both_be_visible(session):
    # TRAP-23
    screening_record=session.replay.live[0]
    screening_later=replace(screening_record,received=session.clock.scored+timedelta(minutes=1))
    assert not screening_visible_versions([screening_later],session.clock.scored)
    assert screening_visible_versions([screening_record],session.clock.scored)==(screening_record,)


def test_clock_reconciles_every_stored_revision(session):
    from screeninterval.booth_history.service import screening_clock_diagnostics
    screening_total=screening_clock_diagnostics(session.source.rows,session.replay,session.clock)
    assert screening_total['total']==len(session.source.rows)
    assert screening_total['by_status']['FUTURE']>=1
    assert screening_total['by_status']['SUPERSEDED']>=1
    assert screening_total['queued']==len(session.replay.live)
    assert screening_total['changes'][0]['excluded_revision']==3


def test_comparison_replays_selected_document(session):
    from screeninterval.booth_history.service import screening_cutoff_comparison
    ticket=next(screening_item for screening_item in session.replay.live if screening_item.revision==2)
    screening_result=screening_cutoff_comparison(session.source.rows,ticket.reference,session.clock.fit_end,session.clock.scored)
    assert screening_result['before'] is None
    assert screening_result['after']['revision']==2
    assert screening_result['changed']
    screening_same=screening_cutoff_comparison(session.source.rows,ticket.reference,session.clock.scored,session.clock.scored)
    assert screening_same['before']==screening_same['after']
    assert not screening_same['changed']


def test_overlapping_identity_removed_even_when_event_is_revised(session):
    from screeninterval.booth_history.contracts import screening_Window
    from screeninterval.booth_history.timeline import screening_drop_overlaps
    screening_record=session.replay.calibration.booked[0]
    window=screening_Window('later',(session.clock.fit_end,session.clock.calibration_end),(screening_record,),())
    after=screening_drop_overlaps(window,{screening_record.reference})
    assert after.count()==0
    assert after.excluded==((screening_record.reference,'ALREADY_SEEN'),)
