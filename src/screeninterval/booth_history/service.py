from datetime import timedelta
from .contracts import screening_Replay
from .timeline import screening_make_window, screening_drop_overlaps, screening_outstanding, screening_visible_versions


def screening_for_decision(records, clock):
    records = tuple(records)
    gap = timedelta(hours=clock.embargo_hours)
    screening_fit = screening_make_window(records, '训练', clock.opened, clock.fit_end, gap)
    if screening_fit.count() < 12:
        raise ValueError('已成熟的训练单据少于 12 条')
    screening_cal = screening_make_window(records, '校准', clock.fit_end, clock.calibration_end, gap)
    screening_cal = screening_drop_overlaps(screening_cal, screening_fit.row_keys())
    screening_audit = screening_make_window(records, '留出', clock.calibration_end, clock.scored, gap)
    screening_observed = screening_fit.row_keys() | screening_cal.row_keys()
    screening_audit = screening_drop_overlaps(screening_audit, screening_observed)
    live, screening_carried = screening_outstanding(records, clock.scored, screening_observed | screening_audit.row_keys())
    return screening_Replay(screening_fit, screening_cal, screening_audit, live, screening_carried)


def screening_revision_chain(records, reference, at):
    screening_relevant = tuple(sorted((row for row in records if row.reference == reference), key=lambda row: row.revision))
    screening_visible = screening_visible_versions(screening_relevant, at)
    screening_winner = screening_visible[0].revision if screening_visible else None
    return tuple({**row.public(), 'state': '未到达' if row.received > at else
                  '使用中' if row.revision == screening_winner else '已替代'}
                 for row in screening_relevant)


def screening_embargo_audit(replay):
    screening_groups = [replay.fit, replay.calibration, replay.audit]
    return {'windows': replay.sections(), 'eligible': sum(screening_group.count() for screening_group in screening_groups),
            'pending_delivery': list(replay.carried),
            'label_not_mature': sum(screening_reason == 'LABEL_NOT_MATURE' for screening_group in screening_groups for _, screening_reason in screening_group.excluded)}


def screening_clock_diagnostics(records, replay, clock):
    from collections import Counter
    from .timeline import screening_visible_versions
    screening_active = screening_visible_versions(records, clock.scored)
    screening_by_key = {ticket.reference: ticket for ticket in screening_active}
    screening_transitions = Counter()
    screening_changes = []
    for screening_record in sorted(records, key=lambda screening_item:(screening_item.reference,screening_item.revision)):
        if screening_record.received > clock.scored or screening_record.happened > clock.scored:
            screening_transitions['FUTURE'] += 1
            screening_visible = screening_by_key.get(screening_record.reference)
            if screening_visible:
                screening_changes.append({'reference':screening_visible.reference,'active_version':screening_visible.revision,
                                'excluded_revision':screening_record.revision,'received':screening_record.received.isoformat()})
        elif screening_by_key[screening_record.reference].revision != screening_record.revision:
            screening_transitions['SUPERSEDED'] += 1
        elif screening_record.resolved and screening_record.resolved <= clock.scored:
            screening_transitions['CLOSED'] += 1
        else:
            screening_transitions['OPEN'] += 1
    return {'by_status':dict(screening_transitions),'changes':screening_changes,'total':sum(screening_transitions.values()),
            'queued':len(replay.live),'oldest_live':min((r.happened.isoformat() for r in replay.live),default=None)}
def screening_cutoff_comparison(records,reference,at,other):
    screening_earlier = screening_revision_chain(records,reference,min(at,other))
    screening_later = screening_revision_chain(records,reference,max(at,other))
    screening_selected = lambda values: next((row for row in values if row['state']=='使用中'),None)
    return {'before':screening_selected(screening_earlier),'after':screening_selected(screening_later),'changed':screening_selected(screening_earlier)!=screening_selected(screening_later)}
