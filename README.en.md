# SDACS · Multi-drone airspace simulator

**Find scheduling conflicts between drone teams and compare alerts across simulated fleet sizes.** SDACS (Swarm Drone Airspace Control System) is a research and teaching project that began as a capstone in the Department of Drone and Mechanical Engineering at Mokpo National University.

[**Launch the 3D demo**][demo] · [Python quick start](#python-quick-start) · [Linux AppImage][linux] · [Web ZIP][webzip] · [Windows and macOS builds](#desktop-builds) · [한국어](README.md)

[![CI](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml/badge.svg?branch=main)][ci]
[![Desktop Build](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml/badge.svg)][desktop]
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![v1.5.0](https://img.shields.io/badge/v1.5.0-00796B)][release]
[![MIT](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

[![SDACS 3D demo with a scenario selector on the left, virtual airspace in the center, aircraft status on the right and an event log below.](docs/images/auto/sim_swarm_3d.png)][demo]

**First visit?** Open the [3D demo][demo], select **경로 충돌 (100대)** (crossing routes, 100 drones) and click **시작** (Start). Use **일시정지** (Pause) to compare the event log with the aircraft status panel. The demo runs its own simulation in the browser.

| Goal | Start here | What to inspect |
|---|---|---|
| Demonstrate or teach | [Web demo][demo] or [local server](#local-web-demo) | Aircraft movement and the sequence of events |
| Coordinate schedules | [Reservation example](#reservation-example) | Overlapping bookings and missed deadlines |
| Test an algorithm | [Python quick start](#python-quick-start) | JSON counts for alerts, collisions and completed flight legs |
| Build or test the app | [Desktop builds](#desktop-builds) · [Development and testing](#development-and-testing) | Platform packages and regression results |

> Booking decisions and simulation metrics cannot establish flight authorization, safety, operational capacity or regulatory compliance. Aircraft integration and field trials require independent validation.

## Industry use cases

| Sector | Question to investigate | Possible pilot deliverable |
|---|---|---|
| Asset inspection | If an inspection runs 10 minutes late, who needs to reschedule? | Overlapping slots by time |
| Construction and surveying | Can a change in task order preserve the filming deadline? | Original and revised schedules |
| Delivery and logistics | Which simulated conditions produced close calls? | Congestion cases to test next |
| Manufacturing and traffic management software | Did an update change alerts for the same inputs? | Reproducible regression cases |
| Training | Which aircraft did trainees check first in the same scene? | Discussion notes based on the event log |
| Public test facilities | Which applicants requested the same area at overlapping times? | Requests to review together |

Teams prepare these deliverables by interpreting the results. Automatically importing site maps, order data or company schedules requires additional integration.

## Reservation example

Team A needs 20 minutes for inspection. Team B needs 15 minutes for filming and **must finish by 09:30**. Two different aircraft use the same sector and altitude band at equal priority. A registers first in every case.

| Plan | A · Inspection | B · Filming | Overlap | B booking | B deadline |
|---|---|---|---:|---|---|
| Original | 09:00–09:20 | 09:10–09:25 | 10 min | Rejected | On time |
| Delay filming | 09:00–09:20 | 09:25–09:40 | 0 min | Accepted | 10 min late |
| Film first | 09:20–09:40 | 09:00–09:15 | 0 min | Accepted | On time |

Delaying filming misses the deadline. Reversing the order preserves both task durations if B can start 10 minutes earlier and A can start 20 minutes later. The example sets no deadline for A.

<details>
<summary>Reproduce the three cases in Python</summary>

Run this code from the repository root. Inputs are minutes after 09:00. The [reservation module](simulation/airspace_reservation.py) receives seconds. The tuple contains overlap in minutes, acceptance of B's request and minutes past B's deadline. The example calculates overlap and lateness from the proposed times even when the module rejects the request.

```python
from simulation.airspace_reservation import AirspaceReservation

def compare(a_start, a_end, b_start):
    book = AirspaceReservation()
    b_end = b_start + 15
    book.reserve("A", (2, 3), a_start * 60, a_end * 60)
    accepted = book.reserve("B", (2, 3), b_start * 60, b_end * 60) is not None
    overlap = max(0, min(a_end, b_end) - max(a_start, b_start))
    return overlap, accepted, max(0, b_end - 30)

assert compare(0, 20, 10) == (10, False, 0)
assert compare(0, 20, 25) == (0, True, 10)
assert compare(20, 40, 0) == (0, True, 0)
```

The module skips bookings with the same aircraft ID and treats adjacent time intervals as non-overlapping. Smaller priority numbers rank higher. If an existing booking has priority `4`, a conflicting request at priority `2` can cancel it.

To find all conflicts in an intake list, check each pair in a fresh reservation book. Sequential registration drops rejected requests from later comparisons. Ten requests yield 45 distinct pairs.

</details>

## Python quick start

Use [Python 3.10 or newer](pyproject.toml). The [CI matrix](.github/workflows/ci.yml) covers Python 3.10, 3.11 and 3.12.

```sh
git clone https://github.com/sun475300-sudo/swarm-drone-atc.git
cd swarm-drone-atc
python -m venv .venv
```

Activate the virtual environment with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS and Linux.

```sh
python -m pip install -e .
python main.py simulate --duration 60 --drones 20 --seed 42 --output results/run20.json
python main.py simulate --duration 60 --drones 50 --seed 42 --output results/run50.json
```

Compare these four fields in `results/run20.json` and `results/run50.json`. This [example CI run][example-run] at [commit 94985570][commit] used seed 42 and 60 simulated seconds per fleet size, with one run each.

| [JSON field](simulation/analytics.py) | Meaning | 20 drones | 50 drones |
|---|---|---:|---:|
| `conflicts_total` | Potential route conflict events | 49 | 229 |
| `near_miss_count` | Near misses | 0 | 4 |
| `collision_count` | Simulated collisions | 0 | 0 |
| `completed_legs` | Completed flight legs | 0 | 0 |

A single encounter can produce multiple events. Neither run completed a flight leg, so these results cannot establish fleet capacity or deliveries per hour. Extend the duration and vary the seed to compare alerts alongside completed legs.

<details>
<summary>Run scenarios and benchmarks</summary>

```sh
python main.py scenario --list
python main.py scenario weather_disturbance --runs 3 --seed 42 --duration 120
python main.py benchmark --scenario 01_corridor_crossing --method sdacs_hybrid --seed 0 --output results/bench.json
```

The [scenario runner](simulation/scenario_runner.py) reads [YAML settings](config/scenario_params/) and derives a seed for each run from the base seed. The [benchmark suite](benchmarks/README.md) has its own scenarios and methods. Use `python main.py --help` to list commands or `python main.py scenario --help` for scenario options.

</details>

## Local web demo

From the repository root, run `python scripts/serve.py`. The [local server](scripts/serve.py) opens the browser and prints the URL. It starts at port `8123` and looks for a free port if needed. Press `Ctrl+C` to stop it. Run `python scripts/serve.py --page maritime` for the [maritime simulator][sea].

For the [web ZIP][webzip], extract the archive, enter the `simulator/` directory and run `python -m http.server 8080 --bind 127.0.0.1`. Open the [local demo](http://127.0.0.1:8080/simulator.html). Opening the HTML file directly may block the 3D modules.

<details>
<summary>Check the v1.5.0 web ZIP checksum</summary>

The SHA-256 in the [release notes][release] differs from the [GitHub asset metadata][assets]. The digest of `SDACS-Simulator-Web-v1.5.0.zip` downloaded on 2026-12-16 matched the asset metadata.

```text
b035348e4af60d21392ebb9149e7b71dd4b7a8395d783890b6a07df1e0e3a8d2
```

For a reproducible source reference, check out a specific commit and run `python scripts/build_simulator.py` to generate `build/simulator/`.

</details>

## Desktop builds

The [v1.5.0 release][release] provides a web ZIP and a [Linux x64 AppImage][linux]. The [three-platform build record][desktop-run] also covers Windows and macOS. Build those packages from source. Windows development builds are unsigned. Physical-device installation and notarization on macOS still need verification.

```sh
chmod +x SDACS-Simulator-1.5.0-x86_64.AppImage
./SDACS-Simulator-1.5.0-x86_64.AppImage
```

For a source build, use Node.js 22 as in [desktop CI](.github/workflows/desktop-build.yml) and run `npm install` at the repository root. Only `frontend/` has a lockfile. Run the [build command](package.json) on the target operating system.

| Platform | Command | Output in `dist-desktop/` |
|---|---|---|
| Windows x64 | `npm run dist:win` | NSIS installer `*-x64.exe` and portable `*-portable.exe` |
| Linux | `npm run dist:linux` | AppImage |
| macOS | `npm run dist:mac` | DMG |

The default Electron app bundles the browser simulation. For the optional Python backend on Windows, see the `-IncludePython` option in the [PowerShell build script](scripts/build_desktop.ps1).

## Development and testing

The [Python engine](simulation/simulator.py) runs a SimPy simulation and the [analytics module](simulation/analytics.py) aggregates results. The [browser simulator](swarm_3d_simulator.html) runs separately using Three.js. After editing the root HTML file, run `python scripts/build_simulator.py` to refresh the deployment copies.

<details>
<summary>Dashboard, API and WebSocket integration</summary>

| Component | Command | Default port |
|---|---|---:|
| [Dash dashboard](visualization/) | `python main.py visualize --drones 30` | 8050 |
| [FastAPI](api/fastapi_server.py) | Run `python -m pip install -r requirements.txt`, then `python main.py api --host 127.0.0.1` | 8000 |
| [React management UI](frontend/) | In `frontend/`, run `npm ci` and then `npm run dev` | 3000 |
| [WebSocket bridge](simulation/ws_bridge.py) | `python simulation/ws_bridge.py --drones 50` | 8765 |

Run the bridge and local web server in separate terminals. Append `?live=1` to the local demo URL. Python and the browser use different aircraft ID formats (`DR000` and `DR-001`). Verify the mapping for each aircraft after connecting.

</details>

<details>
<summary>Quick checks and full CI</summary>

```sh
python -m pip install -e ".[dev]"
python -m pytest -o addopts="-q" tests/test_main_cli.py tests/test_scenario_runner.py tests/test_analytics.py tests/test_ws_bridge.py tests/test_phase76_91.py::TestAirspaceReservation
python scripts/build_simulator.py --check
```

These commands run selected tests. See the [CI workflow](.github/workflows/ci.yml) for the full regression suite and coverage threshold. For encoding issues on Windows, set `$env:PYTHONUTF8 = "1"` in PowerShell.

- **Web** — Run `npm install` and `npm run pw:install` at the root. Start `python scripts/serve.py --no-browser --port 8123` and run `npm run smoke` in a second terminal. Set `SIM_URL` to the printed URL if the server uses a different port.
- **Desktop** — Run `npm run pack` followed by `npm run smoke:desktop:app`. After a Windows portable build, run `node tests/e2e/smoke_desktop_app.mjs --portable`.

</details>

## Documentation and contributions

- [Documentation index](docs/INDEX.md) · [Architecture](docs/architecture.md) · [Reproducibility](docs/REPRODUCIBILITY.md) · [Research](docs/paper/contribution_outline.md)
- [Industry collaboration](docs/track_f/README.md) · [Field trial checklist](docs/EXTERNAL_EXECUTION_CHECKLIST.md) · [Roadmap](ROADMAP.md) · [Versions](VERSION.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Citation](CITATION.cff) · [MIT code license](LICENSE) · [CC BY 4.0 benchmark license](benchmarks/LICENSE)

[demo]: https://sun475300-sudo.github.io/swarm-drone-atc/simulator.html
[sea]: https://sun475300-sudo.github.io/swarm-drone-atc/maritime_detection_simulator.html
[release]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/tag/v1.5.0
[webzip]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/download/v1.5.0/SDACS-Simulator-Web-v1.5.0.zip
[linux]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/download/v1.5.0/SDACS-Simulator-1.5.0-x86_64.AppImage
[assets]: https://api.github.com/repos/sun475300-sudo/swarm-drone-atc/releases/tags/v1.5.0
[ci]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml
[desktop]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml
[desktop-run]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/runs/41038538075
[example-run]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/runs/49646083263/job/152911003779
[commit]: https://github.com/sun475300-sudo/swarm-drone-atc/commit/9498557099b40a96739a12dde1b7367923009cbf
