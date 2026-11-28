from collections import Counter, defaultdict, deque
from .contracts import screening_Placement, screening_Plan
from ..profile import screening_AREA_NAMES

def screening_ranking(items):
    """Bump near-term work into the first board, then order by avoided loss."""
    return sorted(items, key=lambda screening_item: (bool(screening_item.reasons), screening_item.deadline//10,
                                           -screening_item.priority, screening_item.request, screening_item.reference))


def screening_reconcile(placements, budget, quantities):
    screening_booked = sum(screening_item.units for screening_item in placements)
    screening_identifiers = {screening_item.candidate.reference for screening_item in placements}
    if len(screening_identifiers) != len(placements):
        raise ValueError('方案中存在重复单号')
    if screening_booked != sum(quantities.values()) or not 0 <= screening_booked <= budget:
        raise ValueError('方案容量不守恒')
    for screening_item in placements:
        if (screening_item.state == 'scheduled') != (screening_item.units > 0):
            raise ValueError('单据状态与预留量冲突')
        if screening_item.units and screening_item.units != screening_item.candidate.request:
            raise ValueError('存在被拆分的业务单据')
    return screening_Plan(budget, budget-screening_booked, tuple(placements), tuple((area, quantities[area]) for area in screening_AREA_NAMES))
