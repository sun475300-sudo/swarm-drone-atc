"""대시보드가 명령행과 같은 엔진(SwarmSimulator)을 보여 주는지 확인한다."""
from __future__ import annotations

import numpy as np
import pytest

from simulation.simulator import SwarmSimulator
from visualization._domain import SimState
from visualization._engine import advance
from visualization._scene_traces import NFZ_RADIUS_M, build_figure


def _run(state: SimState, seconds: float) -> None:
    for _ in range(round(seconds / state.dt)):
        advance(state, state.dt)


def test_dashboard_flies_the_same_aircraft_as_the_command_line() -> None:
    state = SimState()
    state.reset(12)
    _run(state, 40)
    reference = SwarmSimulator(seed=42, scenario_cfg={"drones": {"default_count": 12}})
    reference.start()
    reference.env.run(until=state.t)
    assert state.t == pytest.approx(40.0)
    for drone_id, drone in reference._drones.items():
        assert np.allclose(state.drones[drone_id].position, drone.position)
    assert any(d.is_active for d in state.drones.values())
    assert all(len(trail) <= state.trail_len for trail in state.trails.values())


@pytest.mark.parametrize("scenario", ["weather_disturbance", "adversarial_intrusion", "comms_loss"])
def test_choosing_a_scenario_applies_its_conditions(scenario: str) -> None:
    state = SimState()
    state.reset(20, scenario)
    assert len(state.drones) == 20
    if scenario == "weather_disturbance":
        assert np.linalg.norm(state.wind) > 1.0
    elif scenario == "adversarial_intrusion":
        assert sum(d.profile_name == "ROGUE" for d in state.drones.values()) == 3
    else:
        assert state.engine._comms_outages["drone_count"] == [1, 10]


def test_wind_switch_adds_to_the_running_simulation() -> None:
    state = SimState()
    state.reset(5)
    assert np.allclose(state.wind, 0.0)
    state.set_wind(True)
    assert np.allclose(state.wind, [2.0, -1.5, 0.0])
    state.set_wind(False)
    assert np.allclose(state.wind, 0.0)


def test_panels_report_events_from_the_engine() -> None:
    state = SimState()
    state.reset(5)
    state.engine.analytics.record_event("COLLISION", 0.0, drone_a="A", drone_b="B")
    _run(state, 1.1)
    assert state.collisions == 1
    assert "충돌률" in {v.threshold_name for v in state.sla_violations}
    assert state.threat_matrix["overall_level"].name == "CRITICAL"
    assert [e.event_type for e in state.timeline._events] == ["COLLISION"]


def test_drawn_no_fly_zone_matches_the_engine() -> None:
    state = SimState()
    state.reset(5)
    zone, = state.engine.planner.nfz_list
    assert NFZ_RADIUS_M == zone["radius_m"]
    mesh = next(t for t in build_figure(state).data if t.name == "비행금지구역")
    assert np.hypot(mesh.x, mesh.y).max() == pytest.approx(zone["radius_m"])


def test_direction_lines_stay_short_enough_to_see_the_aircraft() -> None:
    """원뿔 화살표가 화면 전체를 덮어 드론이 보이지 않던 문제."""
    state = SimState()
    state.reset(20)
    _run(state, 60)
    state.show_apf_field = True
    traces = {t.name: t for t in build_figure(state).data}
    assert not any(t.type == "cone" for t in traces.values())
    for name, longest in (("15초 뒤 위치", 25.0 * 15), ("APF 벡터 필드", 400.0)):
        x, y = (np.array([np.nan if v is None else v for v in axis], dtype=float) for axis in (traces[name].x, traces[name].y))
        length = np.hypot(np.diff(x), np.diff(y))
        assert 0.0 < np.nanmax(length) <= longest + 1e-6
