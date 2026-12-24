"""비행 단계 전이, 고장 처리, 미등록 기체 대응을 실제 엔진에서 확인한다."""
from __future__ import annotations

import numpy as np
import pytest

from simulation.drone_agent import _clamp_speed
from simulation.simulator import SwarmSimulator
from src.airspace_control.agents.drone_state import FailureType, FlightPhase

HERE = np.array([1000.0, 2000.0, 60.0])


def _start(n: int = 1, **cfg):
    sim = SwarmSimulator(seed=1, scenario_cfg={"drones": {"default_count": n}, **cfg})
    sim.start()
    sim.env.run(until=0.05)
    return sim, list(sim._drones.values())


def _place(drone, phase: FlightPhase, altitude: float = 60.0, goal=(1000.0, -3000.0, 60.0)) -> None:
    drone.position = np.array([HERE[0], HERE[1], altitude])
    drone.goal = None if goal is None else np.array(goal)
    drone.waypoints = []
    drone.battery_pct = 80.0
    drone.flight_phase = phase


@pytest.mark.parametrize(("phase", "altitude", "goal", "expected"), [
    (FlightPhase.TAKEOFF, 59.0, (1000.0, -3000.0, 60.0), FlightPhase.ENROUTE),
    (FlightPhase.ENROUTE, 60.0, (1000.0, 1950.0, 60.0), FlightPhase.LANDING),   # 목적지 80m 안
    (FlightPhase.ENROUTE, 60.0, None, FlightPhase.LANDING),
    (FlightPhase.EVADING, 60.0, None, FlightPhase.LANDING),
    (FlightPhase.EVADING, 60.0, (1000.0, -3000.0, 60.0), FlightPhase.ENROUTE),  # 회피 시한이 없으면 바로 복귀
    (FlightPhase.LANDING, 1.0, (1000.0, -3000.0, 60.0), FlightPhase.GROUNDED),
])
def test_phase_changes(phase, altitude, goal, expected) -> None:
    sim, (drone,) = _start()
    _place(drone, phase, altitude, goal)
    sim.env.run(until=0.35)
    assert drone.flight_phase == expected


def test_landing_recharges_and_assigns_the_next_flight() -> None:
    sim, (drone,) = _start()
    _place(drone, FlightPhase.LANDING, 1.0)
    before = drone.goal.copy()
    sim.env.run(until=0.35)
    assert drone.position[2] == 0.0
    assert drone.battery_pct == 100.0
    assert not np.allclose(drone.goal, before)


def test_waiting_on_the_ground_uses_no_battery() -> None:
    sim, (drone,) = _start(controller={"clearance_timeout_s": 1000})
    drone.battery_pct = 15.0  # 20% 이하라 이륙하지 않는다
    sim.env.run(until=60)
    assert drone.flight_phase == FlightPhase.GROUNDED
    assert drone.battery_pct == 15.0


def test_low_battery_forces_a_landing() -> None:
    sim, (drone,) = _start()
    _place(drone, FlightPhase.ENROUTE)
    drone.battery_pct = 4.5
    sim.env.run(until=1)
    assert drone.failure_type == FailureType.BATTERY_CRITICAL
    assert drone.flight_phase == FlightPhase.LANDING


def test_motor_failure_brings_the_aircraft_down_for_good() -> None:
    sim, (drone,) = _start()
    _place(drone, FlightPhase.ENROUTE)
    drone.failure_type = FailureType.MOTOR_FAILURE
    sim.env.run(until=1)
    assert drone.flight_phase == FlightPhase.FAILED
    sim.env.run(until=200)
    assert drone.position[2] == 0.0
    assert not drone.is_active


def test_hold_lasts_five_seconds() -> None:
    sim, (drone,) = _start()
    _place(drone, FlightPhase.HOLDING)
    sim.env.run(until=4.9)
    assert drone.flight_phase == FlightPhase.HOLDING
    sim.env.run(until=5.5)
    assert drone.flight_phase == FlightPhase.ENROUTE


def test_leaving_the_airspace_triggers_a_return() -> None:
    sim, (drone,) = _start()
    _place(drone, FlightPhase.ENROUTE)
    drone.position[0] = 4600.0  # 경계 5 km의 90%를 넘은 지점
    sim.env.run(until=0.35)
    assert drone.flight_phase == FlightPhase.RTL
    assert np.allclose(drone.goal[:2], [3000.0, 3000.0])


# ── 미등록(ROGUE) 기체 ────────────────────────────────────────

def _head_on(profiles: tuple[str, str]):
    sim, pair = _start(2)
    for drone, side, profile in zip(pair, (-1.0, 1.0), profiles, strict=True):
        _place(drone, FlightPhase.ENROUTE)
        drone.profile_name = profile
        drone.position = HERE + [side * 200.0, 0.0, 0.0]
        drone.goal = HERE - [side * 2000.0, 0.0, 0.0]
    sim.env.run(until=8)
    return pair, [e["target"] for e in sim.analytics._events if e["type"] == "ADVISORY_ISSUED"]


def test_registered_aircraft_evades_an_intruder() -> None:
    (first, second), targets = _head_on(("COMMERCIAL_DELIVERY", "ROGUE"))
    assert targets and set(targets) == {first.drone_id}
    (first, second), targets = _head_on(("ROGUE", "COMMERCIAL_DELIVERY"))
    assert targets and set(targets) == {second.drone_id}


def test_intruders_receive_no_advisories() -> None:
    assert _head_on(("ROGUE", "ROGUE"))[1] == []


def test_landing_aircraft_are_not_counted_as_collisions() -> None:
    sim, (a, b) = _start(2)
    _place(a, FlightPhase.LANDING, 40.0)
    _place(b, FlightPhase.LANDING, 41.0)
    sim.env.run(until=3.05)
    assert "COLLISION" not in sim.analytics.event_counts


# ── 설정과 한계값 ─────────────────────────────────────────────

@pytest.mark.parametrize(("speed", "wind", "limit"), [(20.0, 0.0, 15.0), (5.0, 0.0, 5.0), (20.0, 12.0, 17.0)])
def test_speed_limit_rises_only_in_strong_wind(speed, wind, limit) -> None:
    assert np.linalg.norm(_clamp_speed(np.array([speed, 0.0, 0.0]), 15.0, wind)) == pytest.approx(limit)


def test_missing_config_file_falls_back_to_defaults() -> None:
    sim = SwarmSimulator("no_such_file.yaml", {"drones": {"default_count": 5}, "comms_loss_rate": 2.0}, seed=1)
    assert sim.bounds_m == 5000.0
    assert sim._n_drones == 5
    assert sim.comm_bus.packet_loss_rate == 1.0
