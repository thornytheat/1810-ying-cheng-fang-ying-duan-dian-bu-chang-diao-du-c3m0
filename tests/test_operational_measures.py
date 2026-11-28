from screeninterval.playback_features.derivations import screening_derive,screening_scaled_inputs
from screeninterval.encore_plan.service import screening_demand_and_limits

import pytest

screening_READINGS = (16.5, 7.5, 5.0, 9.5)


def test_restart_pressure_at_working_midpoint():
    screening_actual = screening_derive(screening_READINGS)[4]
    assert screening_actual == pytest.approx(0.25)
    assert screening_scaled_inputs(screening_READINGS)[0] == pytest.approx(0.5)
    assert screening_derive(screening_READINGS)[0] == pytest.approx(0.5)

def test_buffer_horizon_at_working_midpoint():
    screening_actual = screening_derive(screening_READINGS)[5]
    assert screening_actual == pytest.approx(0.25)
    assert screening_scaled_inputs(screening_READINGS)[1] == pytest.approx(0.5)
    assert screening_derive(screening_READINGS)[1] == pytest.approx(0.5)

def test_projector_fatigue_at_working_midpoint():
    screening_actual = screening_derive(screening_READINGS)[6]
    assert screening_actual == pytest.approx(0.25)
    assert screening_scaled_inputs(screening_READINGS)[2] == pytest.approx(0.5)
    assert screening_derive(screening_READINGS)[2] == pytest.approx(0.5)

def test_sync_instability_at_working_midpoint():
    screening_actual = screening_derive(screening_READINGS)[7]
    assert screening_actual == pytest.approx(0.5)
    assert screening_scaled_inputs(screening_READINGS)[3] == pytest.approx(0.5)
    assert screening_derive(screening_READINGS)[3] == pytest.approx(0.5)


def test_encore_plan_independent_dimension_capacity():
    screening_required, screening_minutes, threshold, screening_rank, screening_flags = screening_demand_and_limits(screening_READINGS,11.,(4.,16.))
    assert screening_required == pytest.approx(10.55)
    assert screening_minutes == 53
    assert screening_required > 0 and screening_minutes > 0
    assert not screening_flags and screening_rank > 0

def test_playback_features_source_boundaries():
    screening_floor, screening_ceiling = (1.0, 1.0, 0.0, 0.0), (32.0, 14.0, 10.0, 19.0)
    assert screening_scaled_inputs(screening_floor) == (0.,0.,0.,0.)
    assert screening_scaled_inputs(screening_ceiling) == (1.,1.,1.,1.)
    assert len(screening_derive(screening_floor)) == len(screening_derive(screening_ceiling)) == 8
