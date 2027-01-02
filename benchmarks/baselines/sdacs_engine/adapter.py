"""SDACS adapter — runs the real engine (simulation/simulator.py) on a benchmark scenario.

Drones start in the air already flying to their goals, so take-off clearance and path planning are not
exercised: the trace measures the 1 Hz controller's advisories and the drones' evasion. The engine flies
everyone at its own cruise level (60 m) and cruise speed (10 m/s). Compare with the other methods under
the same altitude and speed (`comparison_experiment.py --altitude 60 --max-speed 10`).
"""
from __future__ import annotations

import time

import numpy as np

from benchmarks.baselines.orca.adapter import Adapter as OrcaAdapter
from simulation.drone_agent import DroneAgent
from simulation.simulator import SwarmSimulator
from src.airspace_control.agents.drone_profiles import DRONE_PROFILES
from src.airspace_control.agents.drone_state import DroneState, FlightPhase
from src.analytics.types import SimulationTrace

PROFILE = "COMMERCIAL_DELIVERY"
TIMED_OUT = "timed_out"


class _AirborneStart(SwarmSimulator):
    """The engine with drones placed en route instead of parked on landing pads."""

    NFZ: list = []  # the default central no-fly zone is not part of the scenarios

    def __init__(self, starts: np.ndarray, goals: np.ndarray, seed: int) -> None:
        self._starts, self._goals = starts, goals
        half_km = float(np.abs(np.vstack([starts, goals])[:, :2]).max()) / 1000 / 0.8  # inside the 90 % geofence
        super().__init__(seed=seed, scenario_cfg={
            "airspace": {"bounds_km": {"x": [-half_km, half_km], "y": [-half_km, half_km]}},
            "drones": {"default_count": len(starts)},
        })

    def _spawn_drones(self) -> None:
        for i, (start, goal) in enumerate(zip(self._starts, self._goals, strict=True)):
            leg = goal - start
            drone = DroneState(
                drone_id=f"DR{i:03d}", position=start.copy(), profile_name=PROFILE, goal=goal.copy(),
                velocity=leg / np.linalg.norm(leg) * DRONE_PROFILES[PROFILE].cruise_speed_ms,
                flight_phase=FlightPhase.ENROUTE,
            )
            drone.planned_distance_m = float(np.linalg.norm(leg))
            self._drones[drone.drone_id] = drone
            self.env.process(DroneAgent(self.env, drone, self, 0.1).run())


class Adapter(OrcaAdapter):
    """Real SDACS controller and drones."""

    name = "sdacs"

    def run(self, hard_wall_time_s: float = 300.0) -> SimulationTrace:
        """메인 실행 루프를 수행한다."""
        from src.utils.rng import get_rng, set_global_seed

        set_global_seed(self.seed)
        rng = get_rng()
        wall_start = time.perf_counter()

        spawns = self._spawn_positions(rng)
        goals = [self._goal_for(i, s, rng) for i, s in enumerate(spawns)]
        x, y = self.bounds.get("x", [0, 1000]), self.bounds.get("y", [0, 1000])
        center = np.array([sum(x) / 2, sum(y) / 2, 0.0])
        level = np.array([1.0, 1.0, 0.0])
        cruise = np.array([0.0, 0.0, DroneAgent.CRUISE_ALT])
        sim = _AirborneStart(
            (np.array(spawns) - center) * level + cruise, (np.array(goals) - center) * level + cruise, self.seed
        )
        sim.start()

        drones = list(sim._drones.values())
        positions = [[tuple((d.position + center).tolist())] for d in drones]
        arrived: list[float | None] = [None] * self.n_agents
        tick_latencies_ms = []
        method = self.name
        for step in range(1, int(round(self.horizon / self.dt)) + 1):
            if time.perf_counter() - wall_start > hard_wall_time_s:
                method = TIMED_OUT  # a half-flown scenario would look safer than it is
                break
            tick_start = time.perf_counter()
            sim.env.run(until=step * self.dt)
            for i, drone in enumerate(drones):
                if drone.drone_id not in sim._drones:
                    continue
                positions[i].append(tuple((drone.position + center).tolist()))
                if drone.flight_phase == FlightPhase.LANDING:  # like the other methods, it leaves on arrival
                    if np.linalg.norm((drone.position - sim._goals[i])[:2]) < DroneAgent.LANDING_TOL:
                        arrived[i] = step * self.dt
                    sim.remove_drone(drone.drone_id)
            tick_latencies_ms.append((time.perf_counter() - tick_start) * 1000.0)

        return self._trace(method, positions, arrived, tick_latencies_ms, wall_start)
