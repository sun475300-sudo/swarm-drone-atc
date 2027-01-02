# SDACS · Swarm Drone Airspace Control System

[한국어](README.md) · **English** · [Project site][home] · [Get started](#get-started) · [User manual (KO)](docs/user_manual.md) · [Documentation (KO)](docs/README.md) · [Test report (KO)](docs/validation/run-report.md)

Use SDACS to **compare flight schedules** for drones sharing an area and **investigate close encounters** in simulated flights. This research and teaching simulator began as a capstone project in the Department of Drone and Mechanical Engineering at Mokpo National University.

## Get started

| Task | How to start | What to check |
|---|---|---|
| [Compare reservations][signal] | Try **Original → Delay filming → Film first** in the browser. | Can a booking go through even if filming finishes late? |
| [Watch a 3D flight][demo] | Select **경로 충돌 (100대)** (crossing routes, 100 drones), then **시작** (Start) and **일시정지** (Pause). | Compare aircraft status with the event log. |
| [Run a Python experiment](#python-quick-start) | Simulate 20 and 50 drones for 60 seconds each using the same seed. | Compare departures and conflict records. |

Both demos run in a browser without installation. The Python experiment uses a separate engine.

[Booking example](#reservation-example) · [Local web demo](#local-web-demo) · [Desktop builds](#desktop-builds) · [Development and testing](#development-and-testing)

> **For research and teaching.** Booking decisions and simulation metrics cannot establish flight authorization, safety, operational capacity or regulatory compliance. Aircraft integration and [field trials (KO)](docs/validation/field-trial.md) require separate validation.

[![SDACS 3D demo with a scenario selector on the left, virtual airspace in the center, aircraft status on the right and an event log below.](docs/images/auto/sim_swarm_3d.png)][demo]

<details>
<summary>How the controller and the two simulators work</summary>

The controller assigns routes to virtual drones that request takeoff. When it predicts a close encounter, it can ask one drone to [change altitude or turn](docs/architecture.md#충돌-회피).

![How the controller guides drones](docs/images/how-it-works-en.svg)

The [browser demo](docs/simulator.html) runs on Three.js. The [Python engine](simulation/simulator.py) runs a SimPy simulation, and the [analytics module](simulation/analytics.py) aggregates the results.

The two programs run independently by default. The browser crossing demo uses 100 drones. The [Python crossing scenario](config/scenario_params/route_conflict.yaml) uses 48 drones in 24 pairs. To display Python data in the browser, follow the WebSocket instructions under [Development and testing](#development-and-testing).

</details>

## Reservation example

Try the [traffic light demo][signal]. Team A needs 20 minutes for inspection. Team B needs 15 minutes for filming and **must finish by 09:30**. Team A has no deadline. The two aircraft use the same sector and altitude band at equal priority. A books first in all three cases.

| Signal | Plan | A · Inspection | B · Filming | Overlap | B booking | B deadline |
|---|---|---|---|---:|---|---|
| 🔴 Red | Original | 09:00–09:20 | 09:10–09:25 | 10 min | Rejected | On time |
| 🟡 Amber | Delay filming | 09:00–09:20 | 09:25–09:40 | 0 min | Accepted | 10 min late |
| 🟢 Green | Film first | 09:20–09:40 | 09:00–09:15 | 0 min | Accepted | On time |

**Filming first meets the deadline and avoids overlap.** Team B must start 10 minutes earlier and Team A 20 minutes later than originally planned. **A green signal does not grant flight clearance.**

<details>
<summary>Change start times offline or compare ten requests</summary>

Use Python 3.10 or later from the repository root. The [example](examples/sky_signal.py) uses the standard library and the [reservation module](simulation/airspace_reservation.py).

```sh
python -m examples.sky_signal --html build/sky-signal.html
```

The terminal prints all three outcomes. Open `build/sky-signal.html` directly and choose **English**. Both start times move in five-minute steps. All 90 combinations are precomputed, so no server is required.

**Check ten requests at once**

```sh
python -m examples.check_schedule docs/validation/sample-schedule.csv --reference docs/validation/sample-reference.csv --output build/pairs.csv
```

The synthetic reference has **six overlapping and 39 non-overlapping pairs**. The comparison creates `build/pairs.csv` and refuses to overwrite an existing file. See the [blind review template](docs/validation/README.md) and [trial plan](docs/validation/field-trial.md) for the review process.

</details>

<details>
<summary>Booking rules and edge cases</summary>

Each comparison starts with a fresh book and registers A first. Overlap and lateness use the requested times even for rejected bookings. A slot includes its start and excludes its end. A full book only accepts another request if it can reuse a cancelled or preempted slot.

The module skips bookings with the same aircraft ID and treats adjacent time intervals as non-overlapping. Smaller priority numbers rank higher. If an existing booking has priority `4`, a conflicting request at priority `2` can cancel it.

To find all conflicts in an intake list, check each pair in a fresh reservation book. Sequential registration drops rejected requests from later comparisons. Ten requests yield 45 distinct pairs.

</details>

## Python quick start

Install [Git](https://git-scm.com/downloads) and [Python](https://www.python.org/downloads/). The [minimum version is 3.10](pyproject.toml). The [CI matrix](.github/workflows/ci.yml) covers Python 3.10, 3.11 and 3.12.

```sh
git clone https://github.com/sun475300-sudo/swarm-drone-atc.git
cd swarm-drone-atc
python -m venv .venv
```

Activate the virtual environment with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS and Linux. Use a new `--output` path on subsequent runs to keep earlier results.

```sh
python -m pip install -e .
python main.py simulate --duration 60 --drones 20 --seed 42 --output results/run20.json
python main.py simulate --duration 60 --drones 50 --seed 42 --output results/run50.json
```

### Reading results after 60 seconds

Compare `results/run20.json` and `results/run50.json`. The [local run report](docs/validation/run-report.md) records one run per size with Python 3.12, seed 42 and 60 simulated seconds.

| [JSON field](simulation/analytics.py) | Meaning | 20 drones | 50 drones |
|---|---|---:|---:|
| `departures` | Takeoffs after approval | 19 | 47 |
| `conflicts_total` | Predicted conflicts and separation violations | 1 | 62 |
| `near_miss_count` | Near misses | 0 | 0 |
| `collision_count` | Simulated collision records | 0 | 0 |
| `completed_legs` | Completed flight legs | 0 | 0 |
| `route_efficiency_mean` | Mean efficiency of completed legs | `null` | `null` |

Three of the 50 drones remained on the ground through the end of the run. A single encounter can generate several records. Both runs report `null` for route efficiency because no leg finished. See [metric definitions (KO)](docs/user_manual.md#결과-읽기).

<details>
<summary>Compare avoidance performance over 600 seconds</summary>

Each value averages five seeds (42, 7, 13, 1, 2) before and after the December 2026 avoidance changes. See [commands for each seed (KO)](docs/REPRODUCIBILITY.md#모의-비행).

| 600-second average | 20 drones | 50 drones | 100 drones |
|---|---:|---:|---:|
| Simulated collision records (before → after) | 2.4 → **0** | 5.8 → **0** | 23.6 → **0** |
| Near misses (before → after) | 7.4 → **0** | 55.0 → **0** | 50.8 → **0.2** |
| Completed legs (before → after) | 11.2 → 11.2 | 28.2 → 26.2 | 54.8 → 52.4 |

With 100 drones, mean simulated collision records fell from 23.6 to 0. Mean completed legs also fell from 54.8 to 52.4 over the same duration.

In January 2027 each drone started to receive its own landing slot, and the avoidance rules were corrected for several drones meeting at one point. With the same five seeds, mean simulated collision records fell from 2.0 to 0 at 200 drones and from 2.4 to 0 at 240 drones. Collisions are not fully eliminated: with more seeds, two occurred in 25 runs at 100 drones and one in 15 runs at 200 drones. See the [scenario results and open limits (KO)](docs/validation/run-report.md).

</details>

<details>
<summary>Run scenarios and benchmarks</summary>

```sh
python main.py scenario --list
python main.py scenario weather_disturbance --runs 3 --seed 42 --duration 120
python main.py benchmark --scenario 01_corridor_crossing --method sdacs_hybrid --seed 0 --output results/bench.json
```

The [scenario runner](simulation/scenario_runner.py) reads [YAML settings](config/scenario_params/) and derives a seed for each run from the base seed. The [benchmark suite](benchmarks/README.md) has its own scenarios and methods. The example uses [`sdacs_hybrid`](benchmarks/baselines/README.md), a simplified model with staggered departures and artificial potential fields. Use `python main.py --help` to list commands or `python main.py scenario --help` for scenario options.

</details>

## Local web demo

Run `python scripts/serve.py` at the repository root or double-click [RUN_SIMULATOR.bat](scripts/RUN_SIMULATOR.bat) on Windows. The [local server](scripts/serve.py) opens the browser and prints the URL. If port `8123` is busy, it selects the next free port. Press `Ctrl+C` to stop it.

<details>
<summary>Run the maritime simulator or the web ZIP</summary>

Launch the [maritime simulator][sea] with `python scripts/serve.py --page maritime` at the repository root.

For the [web ZIP][webzip], extract the archive, enter the `simulator/` directory and run `python -m http.server 8080 --bind 127.0.0.1`. Open the [local demo](http://127.0.0.1:8080/simulator.html). Opening the HTML file directly may block the 3D modules.

**Verify the v1.5.0 web ZIP**

The SHA-256 in the [release notes][release] differs from the [GitHub asset metadata][assets]. The digest of `SDACS-Simulator-Web-v1.5.0.zip` downloaded on 2026-12-16 matched the asset metadata.

```text
b035348e4af60d21392ebb9149e7b71dd4b7a8395d783890b6a07df1e0e3a8d2
```

</details>

## Desktop builds

The [v1.5.0 release][release] includes the web ZIP and [Linux x64 AppImage][linux]. Build the Windows and macOS packages from source. See [build results for all three platforms][desktop-run].

<details>
<summary>Launch the Linux AppImage or build from source</summary>

```sh
chmod +x SDACS-Simulator-1.5.0-x86_64.AppImage
./SDACS-Simulator-1.5.0-x86_64.AppImage
```

Use Node.js 22.12 or later and pnpm. On the target operating system, run `pnpm install` at the repository root. If pnpm requests build approval, see the [release guide (KO)](docs/RELEASE_GUIDE.md#데스크톱-앱).

| Platform | Command | Output in `dist-desktop/` |
|---|---|---|
| Windows x64 | `pnpm run dist:win` | NSIS installer `*-x64.exe` and portable `*-portable.exe` |
| Linux | `pnpm run dist:linux` | AppImage |
| macOS | `pnpm run dist:mac` | DMG |

Windows development builds are unsigned. Installation on a physical Mac and notarization still need verification.

The default Electron app bundles the browser simulation. For the optional Python backend on Windows, see the `-IncludePython` option in the [PowerShell build script](scripts/build_desktop.ps1).

[Desktop CI](.github/workflows/desktop-build.yml) uses Node.js 22.x. [package.json](package.json) pins an exact Electron 45 version. The repository tracks `frontend/package-lock.json`. Local builds leave the published v1.5.0 binaries unchanged.

</details>

## Development and testing

| Task | Source and entry points |
|---|---|
| Run and configure | [CLI](main.py) · [Scheduling examples](examples/) · [Scenarios](config/) |
| Control and measurement | [Controller](src/airspace_control/) · [Simulation](simulation/) · [Tests](tests/) |
| Web and desktop | [Website](docs/index.html) · [3D source](docs/simulator.html) · [App](desktop/) |
| Deployment and validation | [Release guide (KO)](docs/RELEASE_GUIDE.md) · [Docker](docker/README.md) · [Test report (KO)](docs/validation/run-report.md) |

The project site publishes `docs/` directly. Edit the web files in that directory.

<details>
<summary>Test Python, React, browser and desktop components</summary>

```sh
python -m pip install -e ".[dev]"
python -m pytest -o addopts="-q" tests/test_flight_safety.py tests/test_scenario_conditions.py  # avoidance and scenarios, about 1 min
python -m pytest tests/ --ignore=tests/e2e  # excluding the browser suite, about 3 min
```

See the [browser tests](.github/workflows/sim-smoke.yml) and [Python coverage threshold](.github/workflows/ci.yml). For encoding issues on Windows, set `$env:PYTHONUTF8 = "1"` in PowerShell.

- **React dashboard** — Run `pnpm install` and `pnpm test` in `frontend/`.
- **Web** — For browser checks alone, run `pnpm install --ignore-scripts` and `pnpm run pw:install` at the root. Start `python scripts/serve.py --no-browser --port 8123` and run `pnpm run smoke`, `pnpm run smoke:bridge` and `pnpm run smoke:site` in a second terminal. If the port changes, set `SIM_URL` to the full `simulator.html` URL for `smoke` and `smoke:bridge`. For `smoke:site`, set `SDACS_SITE_URL` to the site root. See the [example (KO)](docs/validation/run-report.md#브라우저-검사).
- **Desktop** — Run `pnpm run pack` followed by `pnpm run smoke:desktop:app`. After a Windows portable build, run `node tests/e2e/smoke_desktop_app.mjs --portable`.

</details>

<details>
<summary>Dashboard, API and WebSocket integration</summary>

| Component | Command | Default port |
|---|---|---:|
| [Dash dashboard](visualization/) | `python main.py visualize --drones 30` | 8050 |
| [FastAPI](api/fastapi_server.py) | Run `python -m pip install -e ".[api]"`, then `python main.py api` | 8000 |
| [React management UI](frontend/) | In `frontend/`, run `pnpm install` and then `pnpm run dev` | 3000 |
| [WebSocket bridge](simulation/ws_bridge.py) | `python simulation/ws_bridge.py --drones 50` | 8765 |

The FastAPI dashboard’s `/ws/telemetry` and the 3D viewer’s `ws_bridge` are separate. The dashboard shows a demo until the first accepted submission, then labels the data source and the time since API receipt. `submitted` does not verify the source. Running a scenario or simulation requires the `operator` role or higher ([account setup, KO](docs/user_manual.md)).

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
<summary>Industry use cases</summary>

| Sector | Question to investigate | Possible pilot deliverable |
|---|---|---|
| Asset inspection | If an inspection runs 10 minutes late, who needs to reschedule? | Overlapping slots by time |
| Construction and surveying | Can a change in task order preserve the filming deadline? | Original and revised schedules |
| Delivery and logistics | Which simulated conditions produced close calls? | Congestion cases to test next |
| Manufacturing and traffic management software | Did an update change alerts for the same inputs? | Reproducible regression cases |
| Training | Which aircraft did trainees check first in the same scene? | Discussion notes based on the event log |
| Public test facilities | Which applicants requested the same area at overlapping times? | Requests to review together |

Teams prepare these deliverables by interpreting the results. Automatically importing site maps, order data or company schedules requires additional integration.

</details>

## Documentation and contributions

[![CI](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml/badge.svg?branch=main)][ci]
[![Desktop Build](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml/badge.svg)][desktop]
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![v1.5.0](https://img.shields.io/badge/v1.5.0-00796B)][release]
[![MIT](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

[Documents (KO)](docs/README.md) · [Reports](docs/report/) · [Slides](docs/presentation/README.md) · [Files before the cleanup of 2026-12-24](https://github.com/sun475300-sudo/swarm-drone-atc/tree/ea22448cfea4354df365bc119278eb62032c5069)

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
