from collections import Counter
from .contracts import screening_Placement
from .rules import screening_judge, screening_demand_and_limits
from .solver import screening_ranking, screening_reconcile
from ..profile import screening_AREA_NAMES


def screening_build_plan(candidates, budget, excluded=()):
    if not isinstance(budget, int) or isinstance(budget,bool) or not 0 <= budget <= 5000:
        raise ValueError('可用容量须为 0 至 5000 的整数')
    scope = set(excluded)
    if scope.difference(screening_AREA_NAMES):
        raise ValueError('不可用分区不存在')
    screening_remaining = budget
    quantities = Counter()
    placements = []
    screening_sequence = 0
    for screening_item in screening_ranking(candidates):
        if screening_item.reasons:
            screening_placement = screening_Placement(screening_item,'manual',0,None,screening_item.reasons)
        elif screening_item.area in scope:
            screening_placement = screening_Placement(screening_item,'held',0,None,('AREA_UNAVAILABLE',))
        elif screening_item.prediction < screening_item.cutoff:
            screening_placement = screening_Placement(screening_item,'monitor',0,None,('BELOW_ACTION_THRESHOLD',))
        elif screening_item.request > screening_remaining:
            screening_placement = screening_Placement(screening_item,'waiting',0,None,('CAPACITY_SHORTFALL',))
        else:
            screening_sequence += 1
            screening_remaining -= screening_item.request
            quantities[screening_item.area] += screening_item.request
            screening_placement = screening_Placement(screening_item,'scheduled',screening_item.request,screening_sequence,('CAPACITY_RESERVED',))
        placements.append(screening_placement)
    return screening_reconcile(placements,budget,quantities)


def screening_affected(before, after):
    screening_previous = {screening_item.candidate.reference: screening_item for screening_item in before.queue}
    if set(screening_previous) != {screening_item.candidate.reference for screening_item in after.queue}:
        raise ValueError('待比较方案不属于同一批单据')
    return [{'reference': screening_item.candidate.reference,'from': screening_previous[screening_item.candidate.reference].state,
             'to': screening_item.state, 'units_delta': screening_item.units-screening_previous[screening_item.candidate.reference].units}
            for screening_item in after.queue if screening_item.state != screening_previous[screening_item.candidate.reference].state or screening_item.units != screening_previous[screening_item.candidate.reference].units]


def screening_reserve_sensitivity(candidates, budget, scope):
    screening_pool = tuple(candidates)
    screening_scenarios = sorted({0, max(0,budget//2), budget, min(5000,budget+max(1,budget//4))})
    screening_previous = None
    screening_output = []
    for screening_tests in screening_scenarios:
        screening_projected = screening_build_plan(screening_pool,screening_tests,scope)
        screening_totals = screening_projected.summary()
        screening_winner = {screening_job.candidate.reference for screening_job in screening_projected.queue if screening_job.state=='scheduled'}
        screening_output.append({'capacity':screening_tests,'used':screening_totals['used'],'remaining':screening_totals['remaining'],
                       'routed':sorted(screening_winner),'gained':sorted(screening_winner-screening_previous) if screening_previous is not None else [],
                       'lost':sorted(screening_previous-screening_winner) if screening_previous is not None else []})
        screening_previous = screening_winner
    return screening_output


def screening_availability_impact(candidates, budget):
    screening_frozen = tuple(candidates)
    screening_actual = screening_build_plan(screening_frozen,budget)
    screening_studies = []
    for area in screening_AREA_NAMES:
        screening_withheld = screening_build_plan(screening_frozen,budget,[area])
        screening_changes = screening_affected(screening_actual,screening_withheld)
        screening_studies.append({'area':area,'released':screening_actual.remaining-screening_withheld.remaining,
                        'affected':len(screening_changes),'released_from_area':dict(screening_actual.area_usage)[area],
                        'newly_scheduled':sum(row['to']=='scheduled' and row['from']!='scheduled' for row in screening_changes)})
    return screening_studies
