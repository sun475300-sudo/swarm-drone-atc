# SDACS Benchmark Suite

Ten written scenarios and a common trace format for comparing multi-drone collision-avoidance methods.
Licensed under [CC-BY-4.0](LICENSE). Maintainer: 장선우 (sun475300@gmail.com).

> **Early stage: do not quote results from this suite as SDACS, ORCA or CBS performance.**
>
> - The bundled runners use only the airspace size, the number of drones, their speed limits and the duration.
>   Start positions are random except in scenario 01. No-fly zones, storms, wind, radio loss, crewed aircraft,
>   failures and intruders are written in the scenario files but **not simulated yet**.
> - `sdacs_hybrid` is a simplified stand-in (staggered departures + APF), not the controller in `src/airspace_control/`.
> - `orca` needs `pip install pyrvo`; without it the drones fly straight lines. Measured results and limits of each
>   method: [`baselines/README.md`](baselines/README.md).
>
> For the behaviour of the real SDACS engine, use the [scenario runner](../README.md) and the
> [run report](../docs/validation/run-report.md).

## Run it

```bash
# one run
bash scripts/reproduce/run_one.sh 01_corridor_crossing sdacs_hybrid 42

# vo and sdacs_hybrid on the 7 standard scenarios, 30 seeds each (420 runs)
docker compose -f docker/docker-compose.reproducible.yml run --rm sdacs-repro
```

Set `METHODS` and `SEEDS` to change the second command ([reproduction scripts](../scripts/reproduce/README.md)).
CI reruns three pinned runs and compares their hashes ([what is guaranteed](../docs/REPRODUCIBILITY.md)).

## Scenarios

| # | Scenario | Drones | What it is meant to test |
|---|---|--:|---|
| 01 | Corridor Crossing | 4 | Two streams head on at the same level |
| 02 | Dense Intersection | 16 | Four-way conflict |
| 03 | Emergency Landing | 8 | Priority under disturbance |
| 04 | No-Fly Zone | 8 | Geofence on the shortest path |
| 05 | Weather Diversion | 12 | Moving storm cell |
| 06 | Priority Aircraft | 12 | Crewed aircraft crossing |
| 07 | Communication Loss | 12 | Radio blackout |
| 08 | Stress: High Density | 200 | Capacity |
| 09 | Stress: Failure Cascade | 40 | 10 % lose control, 5 % drop |
| 10 | Stress: Adversarial Swarm | 30 + 8 | Intruders that ignore instructions |

Each folder in `scenarios/` has `manifest.yaml` (settings, targets) and `description.md` (reasoning and expected behaviour).
The numbers under `expected_baseline_performance` were written by hand before any run; they are not measurements.

## Metrics

Definitions are in [EVALUATION_METRICS.md](../docs/paper/EVALUATION_METRICS.md), code in
[`src/analytics/metrics.py`](../src/analytics/metrics.py).

| Metric | Better | Target | Note |
|---|---|---|---|
| **NMR** near-miss rate | lower | < 1e-4 | per drone pair and second |
| **MSD** minimum separation | higher | ≥ 5 m | |
| **PE** path efficiency | higher | ≥ 0.85 | straight distance / flown distance |
| **MS** makespan | lower | – | |
| **RTF** real-time factor | higher | ≥ 5 at 100 drones | depends on the machine |
| **RID-CR**, LAANC latency | – | – | `NaN`: no bundled method models them |

```bash
# keep the full trace of one run and score it
python scripts/run_one_scenario.py 01_corridor_crossing sdacs_hybrid 42 --out trace.json
python -m src.analytics.metrics trace.json

# collect every saved run in one table
python scripts/reproduce/aggregate.py --root results --out results/summary.parquet
```

## Add a method or a scenario

- **Method:** implement the `BaselineAdapter` protocol in [`baselines/_base.py`](baselines/_base.py) and register the name in
  `make_adapter`. [`baselines/vo/adapter.py`](baselines/vo/adapter.py) is a complete example.
- **Scenario:** copy a folder in `scenarios/` and fill in `manifest.yaml` following the [dataset card](DATASET_CARD.md).
  Changing a manifest or adding a scenario is a minor version; changing the schema is a major version.

To cite the suite, use [`CITATION.bib`](CITATION.bib).
