"""회피·바람·비행금지구역·통신 두절이 실제 비행에서 약속대로 동작하는지 확인한다."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pytest

from simulation.simulator import SwarmSimulator
from src.airspace_control.agents.drone_profiles import DRONE_PROFILES
from src.airspace_control.agents.drone_state import CommsStatus, DroneState, FailureType, FlightPhase
from src.airspace_control.avoidance.resolution_advisory import AdvisoryGenerator
from src.airspace_control.comms.message_types import ResolutionAdvisory

AIRBORNE = {FlightPhase.TAKEOFF, FlightPhase.ENROUTE, FlightPhase.EVADING, FlightPhase.HOLDING, FlightPhase.RTL}


def _sim(n: int, seed: int = 1, **cfg) -> SwarmSimulator:
    sim = SwarmSimulator(seed=seed, scenario_cfg={"drones": {"default_count": n}, **cfg})
    sim.start()
    sim.env.run(until=0.05)
    return sim


def _fly(drone: DroneState, position, goal, speed: float = 10.0) -> None:
    """드론을 순항 상태로 옮겨 놓는다."""
    drone.profile_name = "COMMERCIAL_DELIVERY"
    drone.position = np.asarray(position, dtype=float)
    drone.goal = np.asarray(goal, dtype=float)
    heading = (drone.goal - drone.position) / np.linalg.norm(drone.goal - drone.position)
    drone.velocity = heading * speed
    drone.waypoints, drone.current_waypoint_idx = [], 0
    drone.battery_pct = 100.0
    drone.flight_phase = FlightPhase.ENROUTE


def _step(sim: SwarmSimulator, seconds: float, hz: int = 10):
    start = sim.env.now
    for k in range(1, int(seconds * hz) + 1):
        sim.env.run(until=start + k / hz)
        yield sim.env.now


# ── 두 기체의 조우 ────────────────────────────────────────────

MEETING = np.array([2000.0, 2000.0, 60.0])  # 비행금지구역에서 떨어진 지점


def _encounter(angle_deg: float, offset_m: float = 0.0, gap_m: float = 800.0):
    sim = _sim(2)
    first, second = sim._drones.values()
    a = np.radians(angle_deg)
    for drone, u, off in ((first, np.array([1.0, 0, 0]), 0.0), (second, np.array([np.cos(a), np.sin(a), 0]), offset_m)):
        side = np.array([-u[1], u[0], 0.0]) * off
        _fly(drone, MEETING - u * gap_m + side, MEETING + u * gap_m * 1.5 + side)
    return sim, first, second


@pytest.mark.parametrize("offset_m", [0.0, 10.0])
@pytest.mark.parametrize("angle_deg", [180, 150, 120, 90, 60, 30])
def test_crossing_aircraft_stay_separated(angle_deg: float, offset_m: float) -> None:
    sim, a, b = _encounter(angle_deg, offset_m)
    closest = min(float(np.linalg.norm(a.position - b.position)) for _ in _step(sim, 160))
    assert closest >= 15.0  # separation_standards.vertical_min_m


@pytest.mark.parametrize("seconds_left", [5, 6, 7, 8])
def test_head_on_traffic_first_seen_late_is_still_avoided(seconds_left: int) -> None:
    """이륙을 마친 기체가 마주 오는 기체 쪽으로 출발하면 몇 초 전에야 충돌이 예측된다."""
    sim, a, b = _encounter(180, gap_m=10.0 * seconds_left)
    for drone in (a, b):
        drone.goal = drone.goal + drone.velocity * 100
    closest = min(float(np.linalg.norm(a.position - b.position)) for _ in _step(sim, 20))
    assert closest >= 10.0


def test_warning_is_issued_long_before_closest_approach() -> None:
    sim, a, b = _encounter(180)
    distance = {t: float(np.linalg.norm((a.position - b.position)[:2])) for t in _step(sim, 120)}
    closest_at = min(distance, key=distance.get)
    issued = min(e["t"] for e in sim.analytics._events if e["type"] == "ADVISORY_ISSUED")
    assert closest_at - issued >= 20.0


def test_climb_and_descent_stay_within_airframe_rate() -> None:
    sim, a, b = _encounter(180)
    limit = DRONE_PROFILES["COMMERCIAL_DELIVERY"].climb_rate_ms
    assert max(abs(float(d.velocity[2])) for _ in _step(sim, 160) for d in (a, b)) <= limit + 1e-6
    assert a.position[2] == pytest.approx(60.0, abs=1.0)
    assert b.position[2] == pytest.approx(60.0, abs=1.0)


def test_aircraft_taking_off_is_not_told_to_evade() -> None:
    """이륙 중인 기체는 권고를 따를 수 없으므로 지나가는 기체가 피한다."""
    sim = _sim(2)
    cruising, climbing = sim._drones.values()  # ID가 큰 쪽이 원래 회피 대상
    _fly(cruising, MEETING - [150.0, 0, 0], MEETING + [1500.0, 0, 0])
    climbing.position = MEETING * [1, 1, 0] + [0, 0, 10.0]
    climbing.goal = MEETING + [0, 1500.0, 0]
    climbing.flight_phase = FlightPhase.TAKEOFF
    sim.env.run(until=20)
    targets = {e["target"] for e in sim.analytics._events if e["type"] == "ADVISORY_ISSUED"}
    assert targets == {cruising.drone_id}


@pytest.mark.parametrize("seed", range(6))
def test_departure_waits_while_another_aircraft_comes_in_to_the_same_spot(seed: int) -> None:
    sim = _sim(2, seed=seed)
    arriving, waiting = sim._drones.values()
    waiting.position = MEETING * [1, 1, 0]
    waiting.goal = MEETING + [0, 1500.0, 0]
    _fly(arriving, MEETING - [250.0, 0, 0], MEETING + [79.0, 0, 0])  # 목표 80 m 앞에서 내려오기 시작한다
    closest = np.inf
    for _ in _step(sim, 60):
        if waiting.is_active and arriving.is_active:
            closest = min(closest, float(np.linalg.norm(waiting.position - arriving.position)))
    assert closest >= 15.0


def test_descent_is_only_ordered_with_room_below() -> None:
    def cruising(drone_id: str, x: float, vx: float, z: float) -> DroneState:
        return DroneState(drone_id, np.array([x, 0.0, z]), np.array([vx, 0.0, 0.0]), flight_phase=FlightPhase.ENROUTE)

    gen = AdvisoryGenerator(separation_vertical_m=15.0)
    assert gen._classify(cruising("A", 0, 10, 60), cruising("B", 400, -10, 60), 20.0)[0] == "DESCEND"
    assert gen._classify(cruising("A", 0, 10, 40), cruising("B", 400, -10, 40), 20.0)[0] == "CLIMB"


@pytest.mark.parametrize(("occupied_m", "expected"), [((), "DESCEND"), ((37.5,), "CLIMB"), ((37.5, 82.5), "TURN")])
def test_evasion_avoids_levels_used_by_other_aircraft(occupied_m: tuple, expected: str) -> None:
    """피할 고도에 다른 기체가 있으면 반대 고도로, 둘 다 막혔으면 옆으로 피한다."""
    sim = _sim(2 + len(occupied_m))
    a, b, *others = sim._drones.values()
    _fly(a, MEETING - [300.0, 0, 0], MEETING + [1500.0, 0, 0])
    _fly(b, MEETING + [300.0, 0, 0], MEETING - [1500.0, 0, 0])
    for drone, z in zip(others, occupied_m, strict=True):  # 만날 지점의 위아래에 멈춰 있는 두절 기체
        _fly(drone, [*MEETING[:2], z], MEETING + [0, 1500.0, 0])
        drone.comms_status = CommsStatus.LOST
    sim.controller._active_drones.update({d.drone_id: d for d in sim._drones.values()})
    closest = min(
        float(np.linalg.norm(p.position - q.position))
        for _ in _step(sim, 40) for p, q in ((a, b), *((b, d) for d in others))
    )
    first = next(e for e in sim.analytics._events if e["type"] == "ADVISORY_ISSUED")
    assert first["target"] == b.drone_id and first["advisory_type"].startswith(expected)
    assert closest >= 15.0


@pytest.mark.parametrize("headings", [(0, 120, 240), (0, 90, 180), (0, 90, 180, 270)])
def test_aircraft_meeting_at_one_point_are_sent_to_different_levels(headings: tuple) -> None:
    """같은 순간에 권고를 받은 기체끼리 같은 쪽으로 피하면 그 고도에서 다시 만난다."""
    sim = _sim(len(headings))
    fleet = list(sim._drones.values())
    for drone, heading in zip(fleet, np.radians(headings), strict=True):
        course = np.array([np.cos(heading), np.sin(heading), 0.0])
        _fly(drone, MEETING - course * 200, MEETING + course * 1500)
    sim.controller._active_drones.update({d.drone_id: d for d in fleet})
    closest = min(
        float(np.linalg.norm(p.position - q.position)) for _ in _step(sim, 40) for p, q in combinations(fleet, 2)
    )
    issued = [e for e in sim.analytics._events if e["type"] == "ADVISORY_ISSUED"]
    first = [e["advisory_type"] for e in issued if e["t"] == issued[0]["t"]]
    assert len(first) == len(set(first)) == len(headings) - 1
    assert closest >= 15.0


@pytest.mark.parametrize("gap_m", [60.0, 75.0, 90.0])
def test_returning_to_cruise_altitude_waits_for_traffic_already_there(gap_m: float) -> None:
    """회피로 올라갔던 기체가 순항 고도로 돌아가기 시작할 때 그 고도로 마주 오는 기체가 있는 경우."""
    sim, a, b = _encounter(180, gap_m=gap_m)
    b.position[2], b.goal = 82.5, MEETING - [1500.0, 0, 0]
    closest = min(float(np.linalg.norm(a.position - b.position)) for _ in _step(sim, 60))
    assert closest >= 15.0
    assert b.position[2] == pytest.approx(60.0, abs=1.0)


def test_pair_is_checked_again_when_its_advisory_is_replaced() -> None:
    """하강하던 기체가 다른 이유로 상승하면 처음 상대와의 위험을 곧바로 다시 살핀다."""
    sim, a, b = _encounter(180, gap_m=150.0)
    sim.env.run(until=1.5)
    issued = [e for e in sim.analytics._events if e["type"] == "ADVISORY_ISSUED"]
    assert [(e["target"], e["advisory_type"]) for e in issued] == [(b.drone_id, "DESCEND")]
    sim.controller._send_advisory(ResolutionAdvisory("other", b.drone_id, "HOLD", 0.0, 30.0, 1.5, None))
    b.position[2], b.velocity[2] = a.position[2], 0.0
    sim.env.run(until=3.5)
    again = [e for e in sim.analytics._events if e["type"] == "ADVISORY_ISSUED" and e["t"] > 1.5]
    assert again


def test_turning_away_from_a_third_aircraft_does_not_cancel_the_descent() -> None:
    sim = _sim(1)
    drone, = sim._drones.values()
    _fly(drone, MEETING, MEETING + [1500.0, 0, 0])
    for t, kind, size in ((1.0, AdvisoryGenerator.DESCEND, 22.5), (3.0, AdvisoryGenerator.TURN_RIGHT, 30.0)):
        sim.env.run(until=t)
        sim.controller._send_advisory(ResolutionAdvisory(kind, drone.drone_id, kind, size, 30.0, t, None))
    sim.env.run(until=20)
    assert drone.position[2] == pytest.approx(37.5, abs=1.0)
    assert drone.velocity[1] > 3.0  # 북쪽으로 가던 기체가 동쪽으로 틀어 난다


def test_default_fleet_rarely_collides() -> None:
    """수정 전에는 같은 조건에서 충돌 쌍이 실행당 평균 5쌍이었다."""
    pairs = set()
    for seed in (42, 7, 13):
        sim = SwarmSimulator(seed=seed, scenario_cfg={"drones": {"default_count": 50}})
        sim.run(300)
        pairs |= {(seed, e["drone_a"], e["drone_b"]) for e in sim.analytics._events if e["type"] == "COLLISION"}
    assert len(pairs) <= 1


# ── 바람 ──────────────────────────────────────────────────────

def _wind(**model) -> dict:
    return {"weather": {"wind_models": [model]}}


def test_steady_wind_does_not_keep_accelerating_an_evading_aircraft() -> None:
    sim = _sim(1, **_wind(type="constant", speed_ms=3.0, direction_deg=0.0))
    drone, = sim._drones.values()
    _fly(drone, [-2000, 2000, 60], [-2000, -3000, 60])
    drone.flight_phase, drone.evade_end_s = FlightPhase.EVADING, 1e9
    for _ in _step(sim, 5):
        pass
    assert abs(float(drone.velocity[0])) <= 3.0 + 1e-6


def test_wind_is_evaluated_at_each_aircraft_altitude() -> None:
    sim = _sim(1, **_wind(type="shear", low_alt_speed_ms=2.0, high_alt_speed_ms=8.0,
                          direction_deg=0.0, transition_alt_m=60.0))
    drone, = sim._drones.values()
    _fly(drone, [-2000, 2000, 60], [-2000, -3000, 60])
    sim.env.run(until=1)
    expected = sim.wind_models[0].get_wind_vector(drone.position, 1.0)
    assert np.linalg.norm(expected) > 2.5
    assert drone.velocity[0] == pytest.approx(expected[0], abs=0.2)


def test_holding_aircraft_keeps_its_position_in_wind() -> None:
    sim = _sim(1, **_wind(type="constant", speed_ms=8.0, direction_deg=0.0))
    drone, = sim._drones.values()
    _fly(drone, [-2000, 2000, 60], [-2000, -3000, 60])
    drone.flight_phase = FlightPhase.HOLDING
    before = drone.position.copy()
    sim.env.run(until=4)
    assert np.linalg.norm(drone.position - before) < 1.0


# ── 비행금지구역 ──────────────────────────────────────────────

def _inside(position, center, radius) -> bool:
    return float(np.linalg.norm(np.asarray(position)[:2] - np.asarray(center)[:2])) < radius


def test_temporary_zone_does_not_leak_into_other_simulations() -> None:
    first = _sim(1)
    first.controller.add_dynamic_nfz("T1", np.array([1000.0, 1000.0, 60.0]), 300.0, 0.0)
    assert len(first.planner.nfz_list) == 2
    assert len(_sim(1, seed=2).planner.nfz_list) == 1


def test_new_zone_reroutes_aircraft_that_would_cross_it() -> None:
    sim = SwarmSimulator(seed=3, scenario_cfg={"drones": {"default_count": 12}})
    sim.start()
    sim.env.run(until=150)
    drone = next(d for d in sim._drones.values() if d.flight_phase == FlightPhase.ENROUTE
                 and np.linalg.norm((d.target - d.position)[:2]) > 1500)
    ahead = drone.position + drone.velocity / drone.speed * 800.0
    assert sim.controller.add_dynamic_nfz("T1", ahead, 300.0, sim.env.now) >= 1
    for _ in _step(sim, 150, hz=2):
        assert not _inside(drone.position, ahead, 300.0) or drone.flight_phase not in AIRBORNE


def test_zone_boundary_does_not_throw_an_evading_aircraft_from_side_to_side() -> None:
    planner = _sim(1).planner
    just_outside = np.array([-620.0, 0.0, 60.0])
    left, right = (planner.keep_out(just_outside, np.array([15.0, vy, 0.0])) for vy in (0.5, -0.5))
    assert left[0] <= 0.0 and right[0] <= 0.0
    assert np.linalg.norm(left - right) < 2.0


def test_routes_and_flights_avoid_the_no_fly_zone() -> None:
    """금지구역 안의 중앙 착륙장에서 출발한 기체를 빼면 아무도 들어가지 않는다."""
    sim = SwarmSimulator(seed=7, scenario_cfg={"drones": {"default_count": 80}})
    sim.start()
    zone, = sim.planner.nfz_list
    left = {i for i, d in sim._drones.items() if not _inside(d.position, zone["center"], zone["radius_m"])}
    entered = set()
    for _ in _step(sim, 450, hz=1):
        for drone_id, drone in sim._drones.items():
            inside = _inside(drone.position, zone["center"], zone["radius_m"])
            if drone.flight_phase in AIRBORNE and inside and drone_id in left:
                entered.add(drone_id)
            if not inside:
                left.add(drone_id)
    assert not entered


# ── 기체 추가와 제거 ──────────────────────────────────────────

def test_added_aircraft_never_replaces_an_existing_one() -> None:
    sim = _sim(5)
    survivors = [d for i, d in sim._drones.items() if i != "DR002"]
    assert sim.remove_drone("DR002")
    added = sim.add_drone()
    assert len(sim._drones) == 5
    assert all(sim._drones[d.drone_id] is d for d in [*survivors, added])
    with pytest.raises(ValueError, match="DR001"):
        sim.add_drone("DR001")


def test_removed_aircraft_leaves_the_controller() -> None:
    sim = _sim(3)
    sim.env.run(until=2)
    assert "DR001" in sim.controller._active_drones
    sim.remove_drone("DR001")
    sim.env.run(until=60)
    assert "DR001" not in sim.controller._active_drones


# ── 통신 두절과 고장 ──────────────────────────────────────────

def _phases(sim: SwarmSimulator, drone: DroneState, seconds: float) -> list[tuple[float, str]]:
    start, seen = sim.env.now, []
    for t in _step(sim, seconds, hz=2):
        if not seen or seen[-1][1] != drone.flight_phase.name:
            seen.append((t - start, drone.flight_phase.name))
        if drone.flight_phase == FlightPhase.GROUNDED:
            break
    return seen


def test_lost_link_aircraft_loiters_returns_and_lands() -> None:
    sim = _sim(1, lost_link_protocol={"phase1_loiter_s": 20, "phase2_rtl_altitude_m": 90.0})
    drone, = sim._drones.values()
    _fly(drone, [-2500, 2000, 60], [2500, 2000, 60])
    sim.env.run(until=3)
    drone.comms_status = CommsStatus.LOST
    held_at, top = drone.position.copy(), 0.0
    phases = _phases(sim, drone, 1)
    assert [p for _, p in phases] == ["HOLDING"]
    sim.env.run(until=20)
    assert np.linalg.norm(drone.position - held_at) < 5.0
    phases = []
    for t in _step(sim, 300, hz=2):
        top = max(top, float(drone.position[2]))
        if not phases or phases[-1][1] != drone.flight_phase.name:
            phases.append((t, drone.flight_phase.name))
    assert [p for _, p in phases] == ["HOLDING", "RTL", "LANDING", "GROUNDED"]
    assert phases[1][0] == pytest.approx(23.0, abs=1.5)
    assert top == pytest.approx(90.0, abs=2.5)


def test_controller_notices_a_lost_link_once() -> None:
    sim = _sim(1)
    drone, = sim._drones.values()
    _fly(drone, [-2500, 2000, 60], [2500, 2000, 60])
    sim.env.run(until=5)
    drone.comms_status = CommsStatus.LOST
    sim.env.run(until=120)
    assert sim.analytics.event_counts["LOST_LINK_DETECTED"] == 1


def test_gps_loss_holds_then_lands_where_it_is() -> None:
    sim = _sim(1)
    drone, = sim._drones.values()
    _fly(drone, [-2500, 2000, 60], [2500, 2000, 60])
    sim.env.run(until=3)
    drone.failure_type = FailureType.GPS_LOSS
    before = drone.position.copy()
    phases = [p for _, p in _phases(sim, drone, 60)]
    assert phases == ["HOLDING", "LANDING", "GROUNDED"]
    assert np.linalg.norm((drone.position - before)[:2]) < 5.0


def test_cruising_aircraft_keeps_clear_of_one_falling_with_motor_failure() -> None:
    sim = _sim(2)
    cruising, falling = sim._drones.values()
    _fly(cruising, MEETING - [300.0, 0, 0], MEETING + [1500.0, 0, 0])
    _fly(falling, MEETING + [0, 0, 45.0], MEETING + [0, 1500.0, 0])  # 30초 뒤 같은 고도와 위치를 지난다
    falling.failure_type, falling.flight_phase = FailureType.MOTOR_FAILURE, FlightPhase.FAILED
    closest = min(float(np.linalg.norm(cruising.position - falling.position)) for _ in _step(sim, 60))
    assert closest >= 15.0


@pytest.mark.parametrize("phase", [FlightPhase.FAILED, FlightPhase.LANDING])
def test_collisions_with_descending_aircraft_are_counted(phase: FlightPhase) -> None:
    sim = _sim(2)
    a, b = sim._drones.values()
    _fly(a, MEETING, MEETING + [1500.0, 0, 0])
    _fly(b, MEETING + [0, 2.0, 0], MEETING + [1500.0, 0, 0])
    b.flight_phase = phase
    b.failure_type = FailureType.MOTOR_FAILURE if phase == FlightPhase.FAILED else FailureType.NONE
    a.flight_phase = FlightPhase.HOLDING
    sim.env.run(until=1.05)
    assert sim.analytics.event_counts.get("COLLISION") == 1


def test_aircraft_return_to_a_pad_outside_no_fly_zones() -> None:
    sim = _sim(1)
    drone, = sim._drones.values()
    _fly(drone, [900, 0, 60], [3000, 3000, 60])  # 가장 가까운 착륙장은 금지구역 안의 중앙
    drone.flight_phase = FlightPhase.RTL
    zone, = sim.planner.nfz_list
    for _ in _step(sim, 600, hz=1):
        assert not _inside(drone.position, zone["center"], zone["radius_m"])
        if drone.flight_phase == FlightPhase.LANDING:
            break
    assert drone.flight_phase == FlightPhase.LANDING


def test_returning_aircraft_land_apart_from_parked_and_each_other() -> None:
    """귀환하는 기체들이 착륙장 100 m 앞에서 내려, 같은 쪽에서 오면 한 지점에 겹치던 문제."""
    sim = _sim(3)
    parked, a, b = sim._drones.values()
    pad = sim.landing_pads["PAD_NE"]
    parked.position = pad.copy()
    _fly(a, pad + [-500, 0, 60], [-3000, 3000, 60])
    _fly(b, pad + [-700, 0, 60], [-3000, 3000, 60])
    a.flight_phase = b.flight_phase = FlightPhase.RTL
    down = {}
    for _ in _step(sim, 200, hz=2):
        for d in (a, b):
            if d.flight_phase == FlightPhase.LANDING:
                down[d.drone_id] = d.position[:2].copy()
    spots = [pad[:2], *down.values()]
    assert len(spots) == 3
    assert min(np.linalg.norm(p - q) for i, p in enumerate(spots) for q in spots[:i]) >= 45.0


# ── 기록 ──────────────────────────────────────────────────────

def test_a_near_miss_is_counted_once() -> None:
    """같은 순간의 근접을 시뮬레이터와 관제기가 각각 세어 두 배로 기록하던 문제."""
    sim = _sim(2)
    a, b = sim._drones.values()
    _fly(a, [2000, 2000, 60], [4000, 2000, 60])
    _fly(b, [2000, 2007, 60], [4000, 2007, 60])
    sim.env.run(until=2.05)
    assert sim.analytics.event_counts["NEAR_MISS"] <= 2


def test_vertically_separated_aircraft_are_not_a_conflict() -> None:
    sim = _sim(2)
    a, b = sim._drones.values()
    _fly(a, [2000, 2000, 60], [4000, 2000, 60])
    _fly(b, [2000, 2000, 80], [4000, 2000, 60])
    b.flight_phase = FlightPhase.RTL  # 80 m 유지
    sim.env.run(until=3.05)
    assert "CONFLICT" not in sim.analytics.event_counts
