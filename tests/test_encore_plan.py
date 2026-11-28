from dataclasses import replace
import pytest
from screeninterval.encore_plan.service import screening_build_plan,screening_affected,screening_demand_and_limits
from screeninterval.profile import screening_BASE_CAPACITY,screening_AREA_NAMES


def test_default_reservation_reconciles(session):
    # TRAP-24
    plan=screening_build_plan(session.candidates,screening_BASE_CAPACITY)
    screening_used=sum(screening_entry.units for screening_entry in plan.queue)
    assert screening_used>0
    assert screening_used+plan.remaining==screening_BASE_CAPACITY
    assert screening_used==sum(value for _,value in plan.area_usage)
    assert all(screening_entry.units in (0,screening_entry.candidate.request) for screening_entry in plan.queue)


def test_zero_capacity_has_no_phantom_reservations(session):
    screening_result=screening_build_plan(session.candidates,0)
    assert screening_result.remaining==0 and screening_result.summary()['used']==0
    assert 'scheduled' not in screening_result.summary()['states']
    assert screening_result.summary()['total']==len(session.candidates)


def test_rule_order_is_explicit_when_failures_overlap(session):
    # TRAP-19
    screening_force=replace(session.candidates[0],reasons=('HARD_REVIEW','SECOND_REASON'),prediction=0.)
    screening_item=screening_build_plan([screening_force],0,[screening_force.area]).queue[0]
    assert screening_item.state=='manual'
    assert screening_item.resolution==('HARD_REVIEW','SECOND_REASON')


def test_scope_changes_preserve_other_singletons(session):
    area=screening_AREA_NAMES[0]
    screening_narrow=screening_build_plan(session.candidates,screening_BASE_CAPACITY,[area])
    assert 'held' in screening_narrow.summary()['states']
    assert all(screening_entry.candidate.area!=area for screening_entry in screening_narrow.queue if screening_entry.state=='scheduled')


def test_reordering_does_not_reassign_capacity(session):
    screening_standard=screening_build_plan(session.candidates,screening_BASE_CAPACITY)
    screening_reversed_result=screening_build_plan(reversed(session.candidates),screening_BASE_CAPACITY)
    assert screening_standard==screening_reversed_result
    assert screening_affected(screening_standard,screening_reversed_result)==[]


def test_invalid_capacity_or_zone_fails_closed(session):
    for screening_bad in (-1,True,5001,3.5):
        with pytest.raises(ValueError,match='容量'):
            screening_build_plan(session.candidates,screening_bad)
    with pytest.raises(ValueError,match='分区'):
        screening_build_plan(session.candidates,0,['不存在'])


def test_domain_fixture_crosses_hold_rule(session):
    screening_checked=[screening_demand_and_limits(screening_item.readings,10.,(3.,18.)) for screening_item in session.replay.live]
    assert all(request>0 and screening_deadline>0 for request,screening_deadline,_,_,_ in screening_checked)
    assert any(screening_reasons for _,_,_,_,screening_reasons in screening_checked)


def test_capacity_sensitivity_matches_exact_counterfactual(session):
    from screeninterval.encore_plan.service import screening_reserve_sensitivity
    screening_checkpoints=screening_reserve_sensitivity(session.candidates,screening_BASE_CAPACITY,())
    assert screening_checkpoints[0]['capacity']==0 and screening_checkpoints[0]['routed']==[]
    for before,after in zip(screening_checkpoints,screening_checkpoints[1:]):
        assert before['capacity']<after['capacity']
        assert after['used']+after['remaining']==after['capacity']
        assert len(set(after['routed']))==len(after['routed'])
        assert set(after['gained'])==set(after['routed'])-set(before['routed'])
        assert set(after['lost'])==set(before['routed'])-set(after['routed'])


def test_area_impact_accounts_for_reallocation(session):
    from screeninterval.encore_plan.service import screening_availability_impact
    screening_default=screening_build_plan(session.candidates,screening_BASE_CAPACITY)
    for screening_result in screening_availability_impact(session.candidates,screening_BASE_CAPACITY):
        assert screening_result['released_from_area']==dict(screening_default.area_usage)[screening_result['area']]
        after=screening_build_plan(session.candidates,screening_BASE_CAPACITY,[screening_result['area']])
        assert screening_result['released']==screening_default.remaining-after.remaining
        assert screening_result['affected']==len(screening_affected(screening_default,after))
