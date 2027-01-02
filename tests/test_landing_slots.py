"""착륙장 안의 자리 배정: 여러 기체가 같은 지점에 내리지 않는지 실제 엔진으로 확인한다."""

from itertools import combinations

import numpy as np
import pytest

from simulation.drone_agent import DroneAgent
from simulation.simulator import SwarmSimulator
from src.airspace_control.agents.drone_state import FlightPhase


def _gap(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.hypot(*(a - b)[:2]))


@pytest.mark.parametrize("n", [20, 240])
def test_every_drone_gets_its_own_slot(n):
    sim = SwarmSimulator(seed=1, scenario_cfg={"drones": {"default_count": n}})
    sim.start()
    goals = [d.goal for d in sim._drones.values()]
    assert min(_gap(a, b) for a, b in combinations(goals, 2)) >= sim._sep_lateral
    assert not any(sim.planner.in_no_fly_zone(g) for g in goals)


def test_slot_avoids_parked_drones():
    sim = SwarmSimulator(seed=1, scenario_cfg={"drones": {"default_count": 10}})
    sim.start()
    drone, parked, *_ = sim._drones.values()
    pad = np.array([3000.0, 3000.0, 60.0])
    parked.position = np.array([3000.0, 3000.0, 0.0])
    assert parked.flight_phase == FlightPhase.GROUNDED
    assert _gap(sim._free_slot(pad, drone), parked.position) >= sim._sep_lateral


def test_drones_land_on_their_slot_and_never_on_a_parked_drone():
    sim = SwarmSimulator(seed=0, scenario_cfg={
        "airspace": {"bounds_km": {"x": [-2, 2], "y": [-2, 2]}}, "drones": {"default_count": 30},
    })
    landings = []
    assign = sim._assign_goal

    def watch(drone):
        if sim.env.now > 0:
            parked = [d for d in sim._drones.values() if d is not drone and d.flight_phase == FlightPhase.GROUNDED]
            landings.append((
                _gap(drone.position, drone.goal), min((_gap(drone.position, d.position) for d in parked), default=1e9),
            ))
        assign(drone)

    sim._assign_goal = watch
    sim.run(duration_s=400)
    assert len(landings) >= 10
    assert max(off for off, _ in landings) < 5.0
    assert min(gap for _, gap in landings) >= 45.0


@pytest.mark.parametrize("direction_deg", [0, 90, 180, 270])
def test_drone_reaches_its_slot_in_strong_wind(direction_deg):
    """순항 속도(10 m/s)보다 센 바람에서도 자리 앞에 멈추거나 밀려나지 않는다."""
    sim = SwarmSimulator(seed=1, scenario_cfg={
        "drones": {"default_count": 1},
        "weather": {"wind_models": [{"type": "constant", "speed_ms": 12.0, "direction_deg": direction_deg}]},
    })
    sim.start()
    sim.env.run(until=0.05)
    (drone,) = sim._drones.values()
    drone.profile_name = "COMMERCIAL_DELIVERY"
    drone.position = np.array([1000.0, 2000.0, 60.0])
    drone.goal = np.array([1070.0, 2000.0, 60.0])
    drone.waypoints = []
    drone.flight_phase = FlightPhase.ENROUTE
    while drone.flight_phase != FlightPhase.LANDING and sim.env.now < 60:
        sim.env.run(until=sim.env.now + 0.5)
    assert drone.flight_phase == FlightPhase.LANDING
    assert _gap(drone.position, drone.goal) < DroneAgent.LANDING_TOL
