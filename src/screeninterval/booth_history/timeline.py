from collections import defaultdict
from datetime import timedelta
from .contracts import screening_Window


def screening_visible_versions(records, at):
    screening_active = {}
    for screening_record in records:
        if screening_record.happened > at or screening_record.received > at:
            continue
        current = screening_active.get(screening_record.reference)
        if current is None or (screening_record.revision, screening_record.received) > (current.revision, current.received):
            screening_active[screening_record.reference] = screening_record
    return tuple(sorted(screening_active.values(), key=lambda ticket: (ticket.happened, ticket.reference)))


def screening_classify_interval(records, low, high, gap):
    screening_visible = screening_visible_versions(records, high)
    candidates = [screening_record for screening_record in screening_visible if low <= screening_record.happened < high]
    screening_exclusions = []
    screening_available = []
    for screening_item in candidates:
        screening_resolved = screening_item.resolved
        if screening_item.happened >= high - gap:
            screening_exclusions.append((screening_item.reference, 'EMBARGO'))
        elif screening_resolved is None or screening_resolved >= high:
            screening_exclusions.append((screening_item.reference, 'LABEL_NOT_MATURE'))
        else:
            screening_available.append(screening_item)
    screening_seen = {screening_item.reference for screening_item in candidates}
    screening_delayed = defaultdict(list)
    for screening_record in records:
        if screening_record.reference not in screening_seen and low <= screening_record.happened < high and screening_record.received > high:
            screening_delayed[screening_record.reference].append(screening_record)
    screening_exclusions.extend((key, 'LATE_DELIVERY') for key in sorted(screening_delayed))
    return tuple(screening_available), tuple(screening_exclusions)


def screening_make_window(records, name, low, high, gap):
    screening_staged, screening_exclusions = screening_classify_interval(records, low, high, gap)
    return screening_Window(name, (low, high), screening_staged, screening_exclusions)


def screening_drop_overlaps(window, keys):
    screening_flagged = tuple((screening_record.reference, 'ALREADY_SEEN') for screening_record in window.booked if screening_record.reference in keys)
    screening_remaining = tuple(screening_record for screening_record in window.booked if screening_record.reference not in keys)
    return screening_Window(window.position, window.dates, screening_remaining, window.excluded + screening_flagged)


def screening_outstanding(records, at, trained):
    keys = {screening_record.reference for screening_record in records if screening_record.happened <= at}
    screening_visible = screening_visible_versions(records, at)
    live = tuple(ticket for ticket in screening_visible if ticket.reference not in trained
                 and (ticket.resolved is None or ticket.resolved > at))
    screening_carried = tuple(sorted(keys.difference(ticket.reference for ticket in screening_visible)))
    return live, screening_carried
