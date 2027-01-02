"""ORCA adapter — Optimal Reciprocal Collision Avoidance (van den Berg 2011).

Runs the authors' RVO2 library through the `pyrvo` bindings (`pip install pyrvo`).
shortcut: without them the drones fly straight to their goals and avoid nobody. The trace then
says method="straight_line"; install pyrvo before quoting any ORCA result.

RVO2 works in the horizontal plane: drones keep their altitude and avoid each other even when they
fly at different heights. It has no acceleration limit.
"""
from __future__ import annotations

import logging
import math
import time
from typing import Any

from src.analytics.types import (
    AgentTrajectory,
    SimulationTrace,
)

LOGGER = logging.getLogger("sdacs.benchmark")
NO_AVOIDANCE = "straight_line"

ARRIVAL_M = 3.0  # closer than this to the goal counts as arrived
RADIUS_M = 2.6  # two radii keep the centres just over the 5 m near-miss limit
TIME_HORIZON_S = 5.0
MAX_NEIGHBORS = 10
TIE_BREAK = 1e-3  # fraction of the speed; exact head-on symmetry leaves ORCA stuck


class Adapter:
    """ORCA / RVO2 adapter."""

    name = "orca"

    def __init__(self, manifest: dict[str, Any], seed: int) -> None:
        """인스턴스를 초기화한다."""
        self.manifest = manifest
        self.seed = seed
        self.dt = float(manifest.get("dt_seconds", 1.0))
        self.horizon = float(manifest.get("duration_seconds", 60.0))
        self.bounds = manifest.get("airspace", {}).get("bounds_m", {})
        self.kin = manifest.get("agents", {}).get("kinematics", {})
        self.n_agents = int(manifest.get("agents", {}).get("count", 1))

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------

    def _spawn_positions(self, rng) -> list[tuple[float, float, float]]:
        """Generate spawn positions per the manifest's spawn_pattern.

        Falls back to uniform random inside the airspace bounds if the pattern
        is unknown (so smoke tests don't crash on unimplemented patterns).
        """
        pattern = self.manifest.get("agents", {}).get("spawn_pattern", "uniform_random")
        x_lo, x_hi = self.bounds.get("x", [0, 1000])
        y_lo, y_hi = self.bounds.get("y", [0, 1000])
        z_lo, z_hi = self.bounds.get("z", [50, 250])
        positions = []
        for i in range(self.n_agents):
            if pattern == "two_streams":
                # half on x_lo, half on x_hi
                x = x_lo if i < self.n_agents // 2 else x_hi
                y = y_lo + (i % max(1, self.n_agents // 2) + 1) * (y_hi - y_lo) / (self.n_agents // 2 + 1)
                z = (z_lo + z_hi) / 2
            else:
                x = rng.uniform(x_lo, x_hi)
                y = rng.uniform(y_lo, y_hi)
                z = rng.uniform(z_lo, z_hi)
            positions.append((x, y, z))
        return positions

    def _goal_for(self, idx: int, start: tuple[float, float, float], rng) -> tuple[float, float, float]:
        """Pick a goal opposite to the spawn (default), or random."""
        x_lo, x_hi = self.bounds.get("x", [0, 1000])
        y_lo, y_hi = self.bounds.get("y", [0, 1000])
        # Mirror across the airspace centre
        cx = (x_lo + x_hi) / 2
        cy = (y_lo + y_hi) / 2
        gx = 2 * cx - start[0]
        gy = 2 * cy - start[1]
        return (gx, gy, start[2])

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------

    def run(self, hard_wall_time_s: float = 300.0) -> SimulationTrace:
        """메인 실행 루프를 수행한다."""
        from src.utils.rng import get_rng, set_global_seed

        try:
            import pyrvo
        except ImportError:
            pyrvo = None
            LOGGER.warning("pyrvo is not installed: flying straight lines without avoidance, not ORCA")

        set_global_seed(self.seed)
        rng = get_rng()
        wall_start = time.perf_counter()

        spawns = self._spawn_positions(rng)
        goals = [self._goal_for(i, s, rng) for i, s in enumerate(spawns)]
        max_speed = float(self.kin.get("max_speed_m_s", 15.0))

        sim = None
        if pyrvo is not None:
            sim = pyrvo.RVOSimulator(
                self.dt, 2 * max_speed * TIME_HORIZON_S, MAX_NEIGHBORS,
                TIME_HORIZON_S, TIME_HORIZON_S, RADIUS_M, max_speed,
            )
            for x, y, _ in spawns:
                sim.add_agent([x, y])

        positions = [[s] for s in spawns]
        arrived: list[float | None] = [None] * self.n_agents
        tick_latencies_ms = []

        for step in range(int(round(self.horizon / self.dt))):
            if time.perf_counter() - wall_start > hard_wall_time_s:
                break
            tick_start = time.perf_counter()
            velocities = {}
            for i, track in enumerate(positions):
                if arrived[i] is not None:
                    continue
                dx, dy = goals[i][0] - track[-1][0], goals[i][1] - track[-1][1]
                dist = math.hypot(dx, dy)
                if dist < ARRIVAL_M:
                    arrived[i] = step * self.dt
                    if sim is not None:  # RVO2 cannot remove an agent: park it out of everyone's reach
                        sim.set_agent_position(i, [-1e6 * (i + 1), -1e6])
                        sim.set_agent_pref_velocity(i, [0.0, 0.0])
                    continue
                speed = min(max_speed, dist / self.dt)
                velocities[i] = (dx / dist * speed, dy / dist * speed)

            if sim is not None:
                for i, (vx, vy) in velocities.items():
                    nudge = rng.uniform(-TIE_BREAK, TIE_BREAK, 2) * max_speed
                    sim.set_agent_pref_velocity(i, [vx + nudge[0], vy + nudge[1]])
                sim.do_step()
            for i, (vx, vy) in velocities.items():
                if sim is not None:
                    p = sim.get_agent_position(i)
                    x, y = p.x, p.y
                else:
                    x, y = positions[i][-1][0] + vx * self.dt, positions[i][-1][1] + vy * self.dt
                positions[i].append((x, y, spawns[i][2]))
            tick_latencies_ms.append((time.perf_counter() - tick_start) * 1000.0)

        return self._trace(self.name if sim is not None else NO_AVOIDANCE,
                           positions, arrived, tick_latencies_ms, wall_start)

    def _trace(self, method, positions, arrived, tick_latencies_ms, wall_start) -> SimulationTrace:
        return SimulationTrace(
            scenario_id=str(self.manifest.get("id", "unknown")),
            method=method,
            seed=self.seed,
            horizon_seconds=self.horizon,
            dt_s=self.dt,
            wall_clock_seconds=time.perf_counter() - wall_start,
            agents=[
                AgentTrajectory(
                    agent_id=f"drone_{i:02d}", positions=track, goal_reached_at_s=arrived[i], spawn_time_s=0.0
                )
                for i, track in enumerate(positions)
            ],
            tick_latencies_ms=tick_latencies_ms,
        )
