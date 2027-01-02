# Comparison methods

| `--method` | What runs today | Source |
|---|---|---|
| `sdacs` | The real engine, [`SwarmSimulator`](../../simulation/simulator.py), with drones starting in the air | this repo |
| `sdacs_hybrid` | Simplified stand-in for SDACS: departures staggered by the time straight paths cross, then APF. Not the controller in `src/airspace_control/` | this repo |
| `vo` | A small velocity-obstacle rule: steer right when the closest approach is under 3 s away | [Fiorini & Shiller 1998](https://doi.org/10.1177/027836499801700706) |
| `orca` | ORCA from the authors' RVO2 library, through [`pyrvo`](https://pypi.org/project/pyrvo/) (`pip install pyrvo`). Without it: straight lines, no avoidance | [van den Berg et al. 2011](https://gamma.cs.unc.edu/ORCA/) |
| `cbs` | Conflict-free paths planned for all drones before departure with [`cbs.py`](../../simulation/cbs_planner/cbs.py), then flown without replanning | [Sharon et al. 2015](https://doi.org/10.1016/j.artint.2014.11.006) |

A run without avoidance is saved as `"method": "straight_line"`, one where CBS finds no plan as
`"no_plan"`, and an SDACS run cut off by the time limit as `"timed_out"`. `scripts/comparison_experiment.py` leaves them out. Numbers published before December 2026 under the names
ORCA and CBS came from straight-line runs.

## Measured on 2027-01-02

The SDACS engine flies every drone at 60 m and 10 m/s, so all methods were run under those conditions. Near misses are
pairs closer than 5 m, sampled once per second. No-fly zones, storms and radio loss are not simulated.

Scenarios 01–07 (4 to 16 drones), 30 seeds each:

| Method | Runs with a near miss | Smallest distance | Path efficiency |
|---|--:|--:|--:|
| `sdacs` (real engine) | 1 / 210 | 4.99 m | 0.959 |
| `orca` | 5 / 210 | 4.75 m | 1.000 |
| `cbs` | 0 / 188, no plan in 22 | 10.00 m | 0.779 |
| `vo` | 107 / 210 | 0.57 m | 0.949 |
| `sdacs_hybrid` | 137 / 210 | 0.21 m | 0.994 |

Scenario 08 (200 drones in 1 km²), seeds 42–44:

| Method | Near misses in 3 runs | Drones that reached their goal |
|---|--:|--:|
| `sdacs` | 4 (2 of them already at the start) | 234 / 600 |
| `orca` | 1,197 | 600 / 600 |
| `cbs` | no plan | – |

- **SDACS keeps drones farther apart than ORCA but flies longer paths, and it does not scale to 200 drones in 1 km²:** most
  drones are sent back to land or are still evading after 300 s. One such run also takes several minutes to compute.
  The controller used to widen the separation from 50 m to 75 m above 150 drones even when there was no room for it; with that
  rule only 67 of 600 arrived (3 near misses).
- 1 against 5 runs out of 210 is too small a difference to call SDACS safer than ORCA.
- Scenarios 05 and 07 have the same airspace and drone count, so their runs are identical. Scenario 01 has fixed starts.
- `sdacs` starts in the air; take-off clearance and path planning are not exercised.
- `cbs` moves along grid axes, which alone makes its paths longer, and stops after 1,000 search nodes. It found no plan in
  any run of scenarios 08–10. `orca` and `cbs` have no acceleration limit, while `vo` does.

```bash
python scripts/comparison_experiment.py --altitude 60 --max-speed 10 --seeds 30 --scenarios 02_dense_intersection
```

To add a method, implement `BaselineAdapter` from [`_base.py`](_base.py) and register the name in `make_adapter`.
