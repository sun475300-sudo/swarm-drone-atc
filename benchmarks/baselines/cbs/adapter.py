"""CBS adapter — Conflict-Based Search (Sharon et al. 2015) before departure, then flown without replanning.

Uses the planner in simulation/cbs_planner/cbs.py. One grid cell is the distance flown in one time
step, so every planned move takes one step. Moves follow the grid axes, which makes paths longer
than a straight line even without traffic.

If no conflict-free plan is found in time, the trace says method="no_plan": nobody may depart.
"""
from __future__ import annotations

import math
import time

from benchmarks.baselines.orca.adapter import LOGGER
from benchmarks.baselines.orca.adapter import Adapter as OrcaAdapter
from simulation.cbs_planner.cbs import GridNode, cbs_plan, detect_conflict
from src.analytics.types import SimulationTrace

NO_PLAN = "no_plan"
MAX_CT_NODES = 1000


class Adapter(OrcaAdapter):
    """Centralised CBS plan on a grid."""

    name = "cbs"

    def run(self, hard_wall_time_s: float = 300.0) -> SimulationTrace:
        """메인 실행 루프를 수행한다."""
        from src.utils.rng import get_rng, set_global_seed

        set_global_seed(self.seed)
        rng = get_rng()
        wall_start = time.perf_counter()

        spawns = self._spawn_positions(rng)
        goals = [self._goal_for(i, s, rng) for i, s in enumerate(spawns)]
        cell_m = float(self.kin.get("max_speed_m_s", 15.0)) * self.dt
        origin = [self.bounds.get(axis, default)[0] for axis, default in (("x", [0]), ("y", [0]), ("z", [50]))]

        def to_cell(p) -> GridNode:
            return GridNode(*(round((v - o) / cell_m) for v, o in zip(p, origin, strict=True)))

        def to_point(c: GridNode) -> tuple[float, float, float]:
            return tuple(o + v * cell_m for v, o in zip((c.x, c.y, c.z), origin, strict=True))

        ids = [f"drone_{i:02d}" for i in range(self.n_agents)]
        starts = {d: to_cell(p) for d, p in zip(ids, spawns, strict=True)}
        ends = {d: to_cell(p) for d, p in zip(ids, goals, strict=True)}
        grid = {
            axis: [0, math.ceil((high - low) / cell_m)]
            for axis, (low, high) in (
                ("x", self.bounds.get("x", [0, 1000])),
                ("y", self.bounds.get("y", [0, 1000])),
                ("z", self.bounds.get("z", [50, 250])),
            )
        }
        n_steps = int(round(self.horizon / self.dt))

        paths = {}
        if len(set(starts.values())) == self.n_agents:
            paths = cbs_plan(
                starts, ends, grid, max_ct_nodes=MAX_CT_NODES, max_astars=self.n_agents + 2 * MAX_CT_NODES,
                max_time=2 * n_steps, stay_at_goal=False, time_limit_s=hard_wall_time_s,
            )
        solved = (
            len(paths) == self.n_agents
            and all(paths[d][-1] == ends[d] for d in ids)
            and detect_conflict(paths, stay_at_goal=False) is None
        )
        plan_ms = (time.perf_counter() - wall_start) * 1000.0
        if not solved:
            LOGGER.warning("CBS found no conflict-free plan for %d drones", self.n_agents)
            return self._trace(NO_PLAN, [[s] for s in spawns], [None] * self.n_agents, [plan_ms], wall_start)

        # The first and last steps join the real start and goal to their cell centres.
        tracks = [
            [spawn, *(to_point(c) for c in paths[d]), goal]
            for d, spawn, goal in zip(ids, spawns, goals, strict=True)
        ]
        times = [(len(t) - 1) * self.dt for t in tracks]
        arrived = [t if t <= self.horizon else None for t in times]
        return self._trace(self.name, [t[:n_steps + 1] for t in tracks], arrived, [plan_ms], wall_start)
