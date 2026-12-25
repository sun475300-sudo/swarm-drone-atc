# Comparison methods

| `--method` | What runs today | Source |
|---|---|---|
| `sdacs_hybrid` | Simplified stand-in for SDACS: departures staggered by the time straight paths cross, then APF. Not the controller in `src/airspace_control/` | this repo |
| `vo` | A small velocity-obstacle rule: steer right when the closest approach is under 3 s away | [Fiorini & Shiller 1998](https://doi.org/10.1177/027836499801700706) |
| `orca` | ORCA through the `rvo2` library **if it is installed**. Otherwise straight lines with no avoidance | [van den Berg et al. 2011](https://gamma.cs.unc.edu/ORCA/) |
| `cbs` | **Not implemented.** Straight lines with no avoidance | [Sharon et al. 2015](https://doi.org/10.1016/j.artint.2014.11.006) |

A run without avoidance is saved as `"method": "straight_line"`, and `scripts/comparison_experiment.py`
leaves it out. Numbers published before December 2026 under the names ORCA and CBS came from such runs.

`rvo2` is not on PyPI. Build it from [Python-RVO2](https://github.com/sybrenstuvel/Python-RVO2) (needs CMake and Cython).
A CBS planner already exists in `simulation/cbs_planner/cbs.py`; it works on a 50 m grid and is not connected here.

To add a method, implement `BaselineAdapter` from [`_base.py`](_base.py) and register the name in `make_adapter`.
