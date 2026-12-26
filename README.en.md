# SDACS · A traffic light for the sky

**An inspection team and a film crew need the same airspace at the same time. Who goes first, and who waits?** As more drones share the sky, we want the order of flights to be as clear to their operators as a traffic light is to drivers.

SDACS (Swarm Drone Airspace Control System) is a research and teaching simulator that began as a capstone in the Department of Drone and Mechanical Engineering at Mokpo National University. Compare proposed bookings and explore the conditions that trigger alerts in simulated flights.

[Project site][home] · [Documents (KO)](docs/README.md) · [Test report (KO)](docs/validation/run-report.md) · [한국어](README.md)

## How does it work?

![How the controller guides drones](docs/images/how-it-works-en.svg)

Like an airport control tower, this program guides many virtual drones. A **simulator** imitates flights on a computer instead of using real drones.

If you are new here, try steps 1 and 2 below. They open in your browser with nothing to install. From step 3 you need [Python](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads).

## Get started

| Step | Open | What to look for |
|---|---|---|
| 1 · Schedule | [Traffic light demo][signal] | Try **Original → Delay filming → Film first**. Check the overlap and the filming deadline after each change. |
| 2 · Simulated flight | [3D demo][demo] | Choose **경로 충돌 (100대)** (crossing routes, 100 drones). Click **시작** (Start), then **일시정지** (Pause) and compare aircraft status with the event log. |
| 3 · Measurements | [Python quick start](#python-quick-start) | Run 20 and 50 drones with the same seed. Compare departures, alerts, simulated collisions and completed legs. |

The browser and Python run separate simulations. [Booking example](#reservation-example) · [Local web demo](#local-web-demo) · [Desktop builds](#desktop-builds) · [Trial plan (KO)](docs/validation/field-trial.md)

> Booking decisions and simulation metrics cannot establish flight authorization, safety, operational capacity or regulatory compliance. Aircraft integration and field trials require independent validation.

[![SDACS 3D demo with a scenario selector on the left, virtual airspace in the center, aircraft status on the right and an event log below.](docs/images/auto/sim_swarm_3d.png)][demo]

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

| Signal | Plan | A · Inspection | B · Filming | Overlap | B booking | B deadline |
|---|---|---|---|---:|---|---|
| 🔴 Red | Original | 09:00–09:20 | 09:10–09:25 | 10 min | Rejected | On time |
| 🟡 Amber | Delay filming | 09:00–09:20 | 09:25–09:40 | 0 min | Accepted | 10 min late |
| 🟢 Green | Film first | 09:20–09:40 | 09:00–09:15 | 0 min | Accepted | On time |

Red indicates a booking conflict. Amber means filming runs late despite an accepted booking. Green means both scheduling checks passed. **No colour grants flight clearance or establishes safety.** To film first, B must start 10 minutes earlier and A must start 20 minutes later. A has no deadline in this example.

### Try the schedule offline

Use Python 3.10 or later from the repository root. The [example](examples/sky_signal.py) uses the standard library and the [reservation module](simulation/airspace_reservation.py).

```sh
python -m examples.sky_signal --html build/sky-signal.html
```

The terminal prints all three outcomes. Open `build/sky-signal.html` directly and choose **English**. Both start times move in five-minute steps. All 90 combinations are precomputed, so no server is required.

<details>
<summary>Booking rules and edge cases</summary>

Each comparison starts with a fresh book and registers A first. Overlap and lateness use the requested times even for rejected bookings. A slot includes its start and excludes its end. A full book only accepts another request if it can reuse a cancelled or preempted slot.

The module skips bookings with the same aircraft ID and treats adjacent time intervals as non-overlapping. Smaller priority numbers rank higher. If an existing booking has priority `4`, a conflicting request at priority `2` can cancel it.

To find all conflicts in an intake list, check each pair in a fresh reservation book. Sequential registration drops rejected requests from later comparisons. Ten requests yield 45 distinct pairs.

</details>

### Check ten requests at once

```sh
python -m examples.check_schedule docs/validation/sample-schedule.csv --reference docs/validation/sample-reference.csv --output build/pairs.csv
```

The synthetic reference has **six overlapping and 39 non-overlapping pairs**. The comparison creates `build/pairs.csv` and refuses to overwrite an existing file. See the [blind review template](docs/validation/README.md) and [trial plan](docs/validation/field-trial.md) for the review process.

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

Compare `results/run20.json` and `results/run50.json`. The [local run report](docs/validation/run-report.md) records one run per size with Python 3.12, seed 42 and 60 simulated seconds.

| [JSON field](simulation/analytics.py) | Meaning | 20 drones | 50 drones |
|---|---|---:|---:|
| `departures` | Takeoffs after approval | 19 | 47 |
| `conflicts_total` | Potential conflict records | 7 | 46 |
| `near_miss_count` | Near misses | 0 | 0 |
| `collision_count` | Simulated collision records | 0 | 0 |
| `completed_legs` | Completed flight legs | 0 | 0 |
| `route_efficiency_mean` | Mean efficiency of completed legs | `null` | `null` |

Three of the 50 drones remained on the ground through the end of the run. A single encounter can generate several records. Without a completed leg, route efficiency is unmeasured.

Averages of five seeds over 600 seconds. "Before" is the code before the avoidance fixes of December 2026.

| 600-second average | 20 drones | 50 drones | 100 drones |
|---|---:|---:|---:|
| Simulated collision records (before → now) | 2.4 → **0** | 5.8 → **0** | 23.6 → **0** |
| Near misses (before → now) | 7.4 → **0** | 55.0 → **0** | 50.8 → **0.2** |
| Completed legs (before → now) | 11.2 → 11.2 | 28.2 → 26.2 | 54.8 → 52.4 |

These are simulated results and say nothing about real flights. Collisions remain at 200 drones. See the [scenario results and open limits (KO)](docs/validation/run-report.md).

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

On Windows, double-click [scripts/RUN_SIMULATOR.bat](scripts/RUN_SIMULATOR.bat).

From the repository root, run `python scripts/serve.py`. The [local server](scripts/serve.py) opens the browser and prints the URL. It starts at port `8123` and looks for a free port if needed. Press `Ctrl+C` to stop it. Run `python scripts/serve.py --page maritime` for the [maritime simulator][sea].

For the [web ZIP][webzip], extract the archive, enter the `simulator/` directory and run `python -m http.server 8080 --bind 127.0.0.1`. Open the [local demo](http://127.0.0.1:8080/simulator.html). Opening the HTML file directly may block the 3D modules.

<details>
<summary>Check the v1.5.0 web ZIP checksum</summary>

The SHA-256 in the [release notes][release] differs from the [GitHub asset metadata][assets]. The digest of `SDACS-Simulator-Web-v1.5.0.zip` downloaded on 2026-12-16 matched the asset metadata.

```text
b035348e4af60d21392ebb9149e7b71dd4b7a8395d783890b6a07df1e0e3a8d2
```

</details>

## Desktop builds

The [v1.5.0 release][release] provides a web ZIP and a [Linux x64 AppImage][linux]. The [three-platform build record][desktop-run] also covers Windows and macOS. Build those packages from source. Windows development builds are unsigned. Physical-device installation and notarization on macOS still need verification.

```sh
chmod +x SDACS-Simulator-1.5.0-x86_64.AppImage
./SDACS-Simulator-1.5.0-x86_64.AppImage
```

For a source build, run `npm install` at the repository root with Node.js 22.12 or later. [Desktop CI](.github/workflows/desktop-build.yml) uses Node.js 22.x. [package.json](package.json) pins an exact Electron 45 version. Only `frontend/` has a lockfile. Build on the target operating system. Published v1.5.0 binaries are unchanged.

| Platform | Command | Output in `dist-desktop/` |
|---|---|---|
| Windows x64 | `npm run dist:win` | NSIS installer `*-x64.exe` and portable `*-portable.exe` |
| Linux | `npm run dist:linux` | AppImage |
| macOS | `npm run dist:mac` | DMG |

The default Electron app bundles the browser simulation. For the optional Python backend on Windows, see the `-IncludePython` option in the [PowerShell build script](scripts/build_desktop.ps1).

## Development and testing

### Where to edit

| Task | Source and entry points |
|---|---|
| Run and configure | [CLI](main.py) · [Scheduling examples](examples/) · [Scenarios](config/) |
| Control and measurement | [Controller](src/airspace_control/) · [Simulation](simulation/) · [Tests](tests/) |
| Web and desktop | [Website](docs/index.html) · [3D source](docs/simulator.html) · [App](desktop/) |
| Deployment and validation | [Release guide (KO)](docs/RELEASE_GUIDE.md) · [Docker](docker/README.md) · [Test report (KO)](docs/validation/run-report.md) |

[Documents (KO)](docs/README.md) · [Reports](docs/report/) · [Slides](docs/presentation/README.md) · [Files before the cleanup of 2026-12-24](https://github.com/sun475300-sudo/swarm-drone-atc/tree/ea22448cfea4354df365bc119278eb62032c5069)

The [Python engine](simulation/simulator.py) runs a SimPy simulation and the [analytics module](simulation/analytics.py) aggregates results. The [browser simulator](docs/simulator.html) runs separately using Three.js. `docs/` is published as the project site, so edit the web files there.

<details>
<summary>Dashboard, API and WebSocket integration</summary>

| Component | Command | Default port |
|---|---|---:|
| [Dash dashboard](visualization/) | `python main.py visualize --drones 30` | 8050 |
| [FastAPI](api/fastapi_server.py) | Run `python -m pip install -e ".[api]"`, then `python main.py api` | 8000 |
| [React management UI](frontend/) | In `frontend/`, run `npm ci` and then `npm run dev` | 3000 |
| [WebSocket bridge](simulation/ws_bridge.py) | `python simulation/ws_bridge.py --drones 50` | 8765 |

The FastAPI dashboard’s `/ws/telemetry` and the 3D viewer’s `ws_bridge` are separate. The dashboard shows a demo until the first accepted submission, then labels the data source and the time since API receipt. `submitted` does not verify the source. Running a scenario or simulation needs an `operator` account ([account setup, KO](docs/user_manual.md)).

Both the dashboard and the API listen on this computer only. The dashboard has no login, so `--host 0.0.0.0` lets anyone on the same network control it.

For the Python simulation, run the [local web server](scripts/serve.py) and the bridge in separate terminals. Append `?live=1` to the printed address, typically `http://127.0.0.1:8123/simulator.html?live=1`. The browser keeps the Python aircraft IDs (such as `DR000`) and disables its own simulation.

| Badge | Meaning |
|---|---|
| `DEMO` | Browser simulation |
| `WAIT` | Connecting or awaiting the first valid Python snapshot |
| `SIM LIVE` | Receiving Python simulation snapshots |
| `STALE` | No fresh valid data for five seconds of wall time. The last snapshot stays visible. |
| `OFFLINE` | Disconnected. Check the bridge and reload the page. |

The five-second threshold is a display rule. It says nothing about a physical aircraft’s link or flight readiness.

</details>

<details>
<summary>Quick checks and full CI</summary>

```sh
python -m pip install -e ".[dev]"
python -m pytest -o addopts="-q" tests/test_flight_safety.py tests/test_scenario_conditions.py   # avoidance and scenarios, about 1 min
python -m pytest tests/ --ignore=tests/e2e                                                       # everything, about 3 min
```

See the [CI workflow](.github/workflows/ci.yml) for the browser tests and coverage threshold. For encoding issues on Windows, set `$env:PYTHONUTF8 = "1"` in PowerShell.

- **Web** — Run `npm install` and `npm run pw:install` at the root. Start `python scripts/serve.py --no-browser --port 8123` and run `npm run smoke`, `npm run smoke:bridge` and `npm run smoke:site` in a second terminal. Set `SIM_URL` to the printed URL if the server uses a different port.
- **Desktop** — Run `npm run pack` followed by `npm run smoke:desktop:app`. After a Windows portable build, run `node tests/e2e/smoke_desktop_app.mjs --portable`.

</details>

## Documentation and contributions

[![CI](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml/badge.svg?branch=main)][ci]
[![Desktop Build](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml/badge.svg)][desktop]
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![v1.5.0](https://img.shields.io/badge/v1.5.0-00796B)][release]
[![MIT](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

- [User manual (KO)](docs/user_manual.md) · [Architecture (KO)](docs/architecture.md) · [Reproducibility (KO)](docs/REPRODUCIBILITY.md) · [Paper draft](docs/paper/README.md)
- [Changelog (KO)](CHANGELOG.md) · [Open work (KO)](ROADMAP.md)
- [Handover notes (KO)](docs/handover-claude-code.md)
- [Contributing](.github/CONTRIBUTING.md) · [Security](.github/SECURITY.md) · [Citation](CITATION.cff) · [MIT code license](LICENSE) · [CC BY 4.0 benchmark license](benchmarks/LICENSE)

[home]: https://sun475300-sudo.github.io/swarm-drone-atc/?lang=en
[signal]: https://sun475300-sudo.github.io/swarm-drone-atc/sky-signal.html?lang=en
[demo]: https://sun475300-sudo.github.io/swarm-drone-atc/simulator.html
[sea]: https://sun475300-sudo.github.io/swarm-drone-atc/maritime_detection_simulator.html
[release]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/tag/v1.5.0
[webzip]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/download/v1.5.0/SDACS-Simulator-Web-v1.5.0.zip
[linux]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/download/v1.5.0/SDACS-Simulator-1.5.0-x86_64.AppImage
[assets]: https://api.github.com/repos/sun475300-sudo/swarm-drone-atc/releases/tags/v1.5.0
[ci]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml
[desktop]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml
[desktop-run]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/runs/41038538075
