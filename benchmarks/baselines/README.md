# Comparison methods

| `--method` | What runs today | Source |
|---|---|---|
| `sdacs_hybrid` | Simplified stand-in for SDACS: departures staggered by the time straight paths cross, then APF. Not the controller in `src/airspace_control/` | this repo |
| `vo` | A small velocity-obstacle rule: steer right when the closest approach is under 3 s away | [Fiorini & Shiller 1998](https://doi.org/10.1177/027836499801700706) |
| `orca` | ORCA from the authors' RVO2 library, through [`pyrvo`](https://pypi.org/project/pyrvo/) (`pip install pyrvo`). Without it: straight lines, no avoidance | [van den Berg et al. 2011](https://gamma.cs.unc.edu/ORCA/) |
| `cbs` | Conflict-free paths planned for all drones before departure with [`cbs.py`](../../simulation/cbs_planner/cbs.py), then flown without replanning | [Sharon et al. 2015](https://doi.org/10.1016/j.artint.2014.11.006) |

A run without avoidance is saved as `"method": "straight_line"`, and one where CBS finds no plan as `"no_plan"`.
`scripts/comparison_experiment.py` leaves both out. Numbers published before December 2026 under the names
ORCA and CBS came from straight-line runs.

## Measured on 2027-01-02

Near misses are pairs closer than 5 m, sampled once per second. Only the airspace, drone count, speed limit and
duration of each scenario are applied; no-fly zones, storms and radio loss are not.

| Method | Scenarios 01–07 (30 seeds each): runs with a near miss | Smallest distance | Path efficiency | Scenario 08 (200 drones, 5 seeds): near misses |
|---|--:|--:|--:|--:|
| `orca` | 0 / 210 | 5.20 m | 1.000 | 105 |
| `cbs` | 0 / 210 | 15.00 m | 0.775 | no plan in any of the 5 runs |
| `vo` | 1 / 210 | 4.54 m | 0.863 | 156 |
| `sdacs_hybrid` | 31 / 210 | 4.73 m | 0.982 | 81 |

- **These numbers say nothing about the real SDACS controller.** `sdacs_hybrid` is the stand-in, and it does worse than
  ORCA and CBS here. 30 of its 31 runs are scenario 01, which has no random part, so they are one result repeated.
- `cbs` also found no plan in 1 of 5 runs of scenario 09 (40 drones). It stops after 1,000 search nodes.
- `cbs` moves along grid axes (one cell = one second of flight), which alone makes its paths longer. `orca` avoids in the
  horizontal plane only. Neither has an acceleration limit, while `vo` does.

```bash
python scripts/comparison_experiment.py --seeds 30 --scenarios 01_corridor_crossing 02_dense_intersection
```

To add a method, implement `BaselineAdapter` from [`_base.py`](_base.py) and register the name in `make_adapter`.
