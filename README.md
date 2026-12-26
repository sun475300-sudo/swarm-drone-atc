# SDACS · 드론을 위한 ‘하늘의 신호등’

**점검 드론과 촬영 드론이 같은 시간에 같은 구역으로 향합니다. 어느 팀이 먼저 가고 어느 팀이 기다리면 좋을까요?** 드론이 많아지는 시대에 도로의 신호등처럼 그 순서를 알려 주는 관제 시스템을 만들고 싶었습니다.

SDACS(Swarm Drone Airspace Control System)는 국립목포대학교 드론기계공학과 캡스톤 디자인에서 시작한 연구·교육용 공역 시뮬레이터입니다. 가상 시간표를 조정하고 모의 비행에서 경고가 발생한 조건을 비교할 수 있습니다.

[소개 사이트][home] · [문서 안내](docs/README.md) · [검증 결과](docs/validation/run-report.md) · [English](README.en.md)

## 어떻게 안내하나요?

![관제가 드론을 안내하는 순서](docs/images/how-it-works-ko.svg)

비행기를 관제탑이 안내하듯, 여기서는 프로그램이 가상 드론 여러 대를 안내합니다. **시뮬레이터**는 실제 드론 대신 컴퓨터 안에서 비행을 흉내 내는 프로그램입니다.

처음이라면 아래 1번과 2번을 눌러 보세요. 설치하지 않아도 브라우저에서 바로 열립니다. 3번부터는 [Python](https://www.python.org/downloads/)과 [Git](https://git-scm.com/downloads)이 필요합니다.

## 시작하기

| 순서 | 실행 | 확인할 내용 |
|---|---|---|
| 1 · 일정 | [신호등 체험][signal] | **원안 → 촬영 연기 → 촬영 먼저**를 눌러 구역 중복과 마감 초과가 어떻게 달라지는지 비교합니다. |
| 2 · 모의 비행 | [3D 데모][demo] | **경로 충돌 (100대)**에서 **시작 → 일시정지**를 누르고 기체 상태와 이벤트 기록을 대조합니다. |
| 3 · 정량 검토 | [Python 빠른 시작](#python-빠른-시작) | 같은 시드로 20대와 50대를 실행해 이륙·경고·모의 충돌·완료 구간을 비교합니다. |

브라우저의 3D 데모와 Python 모의 비행은 따로 실행됩니다. [예약 비교 예제](#예약-비교-예제) · [로컬 웹 실행](#로컬-웹-실행) · [데스크톱 빌드](#데스크톱-빌드) · [실증 절차](docs/validation/field-trial.md)

> 예약표의 등록 결과와 모의 비행 지표만으로 실제 운항을 승인하거나, 안전성·처리량·법규 적합성을 판정할 수 없습니다. 실기체 연동과 현장 실증은 별도 검증이 필요합니다.

[![SDACS 3D 데모 화면. 중앙에는 가상 공역, 왼쪽에는 시나리오, 오른쪽에는 기체 상태, 하단에는 이벤트 기록이 표시됩니다.](docs/images/auto/sim_swarm_3d.png)][demo]

## 업종별 활용

| 분야 | 담당자가 검토할 질문 | 시범 적용 때 만들 자료 |
|---|---|---|
| 시설 점검 | 앞선 점검이 10분 연장되면 어느 팀과 다시 협의해야 할까? | 시간대별 중복 목록 |
| 건설·측량 | 촬영과 측량의 순서를 바꿔 마감을 지킬 수 있을까? | 변경 전후 작업표 |
| 배송·물류 | 어느 모의 조건에서 근접 경고가 나타났을까? | 후속 시험에 사용할 혼잡 조건 |
| 제조·관제 소프트웨어 | 업데이트 전후 같은 입력에서 경고 기록이 달라졌을까? | 재현 가능한 회귀 시험 목록 |
| 교육 | 같은 장면에서 훈련생들은 어떤 기체를 먼저 확인했을까? | 이벤트 기록을 활용한 토론 자료 |
| 공공 실증 | 신청 구역과 시간이 겹치는 업체는 어디일까? | 이용 일정 협의 목록 |

위 자료는 담당자가 시험 결과를 해석해 만드는 예입니다. 현장 지도, 주문 내역, 사내 일정표의 자동 연동은 별도 개발 범위입니다.

## 예약 비교 예제

점검팀 A는 20분, 촬영팀 B는 15분이 필요합니다. **B팀의 마감은 09:30**입니다. 서로 다른 기체가 같은 구역과 고도대를 쓰고, 우선순위가 같은 상태에서 매번 A팀을 먼저 등록합니다.

| 일정 신호 | 비교안 | A팀 점검 | B팀 촬영 | 중복 | B팀 예약 | B팀 마감 |
|---|---|---|---|---:|---|---|
| 🔴 빨강 · RED | 원안 | 09:00–09:20 | 09:10–09:25 | 10분 | 거절 | 기한 내 |
| 🟡 노랑 · AMBER | 촬영 연기 | 09:00–09:20 | 09:25–09:40 | 0분 | 가능 | 10분 초과 |
| 🟢 초록 · GREEN | 촬영 먼저 | 09:20–09:40 | 09:00–09:15 | 0분 | 가능 | 기한 내 |

먼저 등록한 A팀과 겹치면 빨강입니다. 겹치지 않아도 촬영이 늦으면 노랑입니다. 초록은 이 두 조건을 만족한다는 뜻이며 **실제 비행 허가나 안전 판정으로 쓸 수 없습니다.** 촬영을 먼저 하려면 B팀은 10분 일찍, A팀은 20분 늦게 시작할 수 있어야 합니다. A팀에는 마감 조건을 두지 않았습니다.

### 내 컴퓨터에서 시간표 바꾸기

Python 3.10 이상으로 저장소 루트에서 실행하세요. [예제](examples/sky_signal.py)는 표준 라이브러리와 [예약 모듈](simulation/airspace_reservation.py)만 사용합니다.

```sh
python -m examples.sky_signal --html build/sky-signal.html
```

터미널에 세 결과가 출력됩니다. 생성된 `build/sky-signal.html`을 직접 열어 두 팀의 시작 시각을 5분 단위로 바꾸세요. 90개 조합을 미리 계산하므로 서버 연결이 필요 없습니다.

<details>
<summary>예약 판정 기준과 예외</summary>

매번 새 예약표에서 A팀부터 등록합니다. 예제는 등록이 거절되어도 신청한 시간을 기준으로 중복과 마감 초과를 각각 계산합니다. 예약은 시작 시각을 포함하고 종료 시각을 제외합니다. 가득 찬 예약표에서는 취소된 자리나 우선순위로 대체되는 자리가 있어야 등록할 수 있습니다.

모듈은 같은 기체 번호를 건너뛰고, 종료와 시작 시각이 맞닿으면 중복으로 세지 않습니다. 우선순위는 숫자가 작을수록 높습니다. 예를 들어 기존 예약이 `4`이고 새 신청이 `2`라면, 둘이 겹칠 때 새 신청이 기존 예약을 취소할 수 있습니다.

전체 신청서에서 중복을 찾을 때는 각 쌍을 새 예약표에서 비교하세요. 순차 등록에서 거절된 신청은 다음 검사에 남지 않습니다. 작업 10건의 전체 조합은 45쌍입니다.

</details>

### 일정 10건을 한 번에 대조하기

```sh
python -m examples.check_schedule docs/validation/sample-schedule.csv --reference docs/validation/sample-reference.csv --output build/pairs.csv
```

예시 기준표와 비교하면 **45쌍 중 중복 6쌍, 비중복 39쌍**입니다. 결과는 `build/pairs.csv`에 기록하며 기존 파일을 덮어쓰지 않습니다. [빈 검토표 만들기](docs/validation/README.md)와 [누락·오경보 판정 방법](docs/validation/field-trial.md)을 참고하세요.

## Python 빠른 시작

[Python 3.10 이상](pyproject.toml)이 필요합니다. [CI 설정](.github/workflows/ci.yml)은 3.10, 3.11, 3.12를 사용합니다.

```sh
git clone https://github.com/sun475300-sudo/swarm-drone-atc.git
cd swarm-drone-atc
python -m venv .venv
```

가상환경을 활성화합니다. Windows PowerShell에서는 `.\.venv\Scripts\Activate.ps1`, macOS·Linux에서는 `source .venv/bin/activate`를 실행합니다.

```sh
python -m pip install -e .
python main.py simulate --duration 60 --drones 20 --seed 42 --output results/run20.json
python main.py simulate --duration 60 --drones 50 --seed 42 --output results/run50.json
```

`results/run20.json`과 `results/run50.json`의 [로컬 실행 결과](docs/validation/run-report.md)를 비교했습니다. Python 3.12에서 난수 시드 42, 모의 시간 60초로 조건별 1회 실행했습니다.

| [JSON 지표](simulation/analytics.py) | 의미 | 20대 | 50대 |
|---|---|---:|---:|
| `departures` | 승인 후 이륙 | 19 | 47 |
| `conflicts_total` | 잠재 충돌 감지 기록 | 7 | 46 |
| `near_miss_count` | 근접 경고 | 0 | 0 |
| `collision_count` | 모의 충돌 기록 | 0 | 0 |
| `completed_legs` | 완료한 비행 구간 | 0 | 0 |
| `route_efficiency_mean` | 완료 구간의 평균 경로 효율 | `null` | `null` |

50대 중 3대는 60초가 끝날 때까지 지상에 있었습니다. 한 상황이 여러 번 기록될 수 있습니다. 완료 구간이 없으면 경로 효율을 계산하지 않습니다.

600초로 늘려 시드 5개를 평균한 결과입니다. 이전은 2026년 12월에 회피 기능을 고치기 전입니다.

| 600초 평균 | 20대 | 50대 | 100대 |
|---|---:|---:|---:|
| 모의 충돌 기록 (이전 → 현재) | 2.4 → **0** | 5.8 → **0** | 23.6 → **0** |
| 근접 경고 (이전 → 현재) | 7.4 → **0** | 55.0 → **0** | 50.8 → **0.2** |
| 완료 구간 (이전 → 현재) | 11.2 → 11.2 | 28.2 → 26.2 | 54.8 → 52.4 |

모의 조건에서 나온 기록이며 실제 비행의 안전을 뜻하지 않습니다. 200대에서는 아직 충돌이 남습니다. [시나리오별 결과와 남은 한계](docs/validation/run-report.md)도 함께 확인하세요.

<details>
<summary>시나리오 반복 실행과 벤치마크</summary>

```sh
python main.py scenario --list
python main.py scenario weather_disturbance --runs 3 --seed 42 --duration 120
python main.py benchmark --scenario 01_corridor_crossing --method sdacs_hybrid --seed 0 --output results/bench.json
```

[시나리오 실행기](simulation/scenario_runner.py)는 [YAML 설정](config/scenario_params/)을 읽고 기본 시드에서 실행별 시드를 생성합니다. [벤치마크](benchmarks/README.md)는 별도의 시나리오와 비교 방법을 사용합니다. 전체 명령은 `python main.py --help`, 세부 옵션은 `python main.py scenario --help`로 확인할 수 있습니다.

</details>

## 로컬 웹 실행

Windows에서는 [scripts/RUN_SIMULATOR.bat](scripts/RUN_SIMULATOR.bat)을 더블클릭해도 됩니다.

소스가 있으면 저장소 루트에서 `python scripts/serve.py`를 실행하세요. [로컬 서버](scripts/serve.py)가 브라우저를 열고 주소를 출력합니다. 기본 포트는 `8123`이며 이미 사용 중이면 다음 빈 포트를 찾습니다. 종료는 `Ctrl+C`입니다. [해양 시뮬레이터][sea]는 `python scripts/serve.py --page maritime`로 실행합니다.

[웹 ZIP][webzip]을 받았다면 압축을 풀고 `simulator/` 폴더 안에서 `python -m http.server 8080 --bind 127.0.0.1`을 실행한 뒤 [로컬 화면](http://127.0.0.1:8080/simulator.html)을 여세요. HTML 파일을 직접 열면 브라우저가 3D 모듈을 차단할 수 있습니다.

<details>
<summary>v1.5.0 웹 ZIP의 SHA-256 확인</summary>

[릴리스 설명][release]에 적힌 값과 [GitHub 파일 메타데이터][assets]의 값이 다릅니다. 2026-12-16에 내려받은 `SDACS-Simulator-Web-v1.5.0.zip`의 SHA-256은 파일 메타데이터와 일치했습니다.

```text
b035348e4af60d21392ebb9149e7b71dd4b7a8395d783890b6a07df1e0e3a8d2
```

</details>

## 데스크톱 빌드

[공개 릴리스 v1.5.0][release]에는 웹 ZIP과 [Linux x64 AppImage][linux]가 있습니다. [세 운영체제의 빌드 기록][desktop-run]에서 Windows와 macOS 패키지 생성 결과도 볼 수 있습니다. 두 패키지는 소스에서 직접 빌드합니다. Windows 개발 빌드는 서명되지 않았으며 macOS 실기기 설치와 공증은 추가 확인이 필요합니다.

```sh
chmod +x SDACS-Simulator-1.5.0-x86_64.AppImage
./SDACS-Simulator-1.5.0-x86_64.AppImage
```

소스에서 빌드하려면 Node.js 22.12 이상으로 저장소 루트에서 `npm install`을 실행하세요. [데스크톱 CI](.github/workflows/desktop-build.yml)는 Node.js 22 계열을 사용합니다. [package.json](package.json)에 Electron 45 계열의 정확한 버전을 지정하며 잠금 파일은 `frontend/`에만 있습니다. 대상 운영체제에서 빌드하세요. 이 설정은 기존 v1.5.0 배포 파일을 바꾸지 않습니다.

| 운영체제 | 명령 | `dist-desktop/`에 생성되는 파일 |
|---|---|---|
| Windows x64 | `npm run dist:win` | NSIS 설치형 `*-x64.exe`와 `*-portable.exe` |
| Linux | `npm run dist:linux` | AppImage |
| macOS | `npm run dist:mac` | DMG |

기본 Electron 앱은 브라우저 시뮬레이션을 포함합니다. Windows에서 Python 백엔드까지 포함하려면 [PowerShell 빌드 스크립트](scripts/build_desktop.ps1)의 `-IncludePython` 옵션을 확인하세요.

## 개발과 검증

### 어떤 파일을 열면 될까요?

| 작업 | 원본과 실행 위치 |
|---|---|
| 실행과 설정 | [명령행](main.py) · [일정 예제](examples/) · [시나리오](config/) |
| 관제와 집계 | [관제 모듈](src/airspace_control/) · [모의 비행](simulation/) · [테스트](tests/) |
| 웹과 데스크톱 | [소개 사이트](docs/index.html) · [3D 원본](docs/simulator.html) · [앱](desktop/) |
| 배포와 검증 | [배포 안내](docs/RELEASE_GUIDE.md) · [Docker](docker/README.md) · [점검 보고서](docs/validation/run-report.md) |

[문서 안내](docs/README.md) · [보고서](docs/report/) · [발표 자료](docs/presentation/README.md) · [2026-12-24 정리 전 파일](https://github.com/sun475300-sudo/swarm-drone-atc/tree/ea22448cfea4354df365bc119278eb62032c5069)

[Python 엔진](simulation/simulator.py)은 SimPy로 모의 비행을 실행하고 [통계 모듈](simulation/analytics.py)이 결과를 집계합니다. [웹 원본](docs/simulator.html)은 Three.js로 별도 실행됩니다. `docs/`는 소개 사이트로 그대로 공개되므로 웹 파일은 그 자리에서 고칩니다.

<details>
<summary>대시보드, API, WebSocket 연동</summary>

| 구성 요소 | 실행 | 기본 포트 |
|---|---|---:|
| [Dash 대시보드](visualization/) | `python main.py visualize --drones 30` | 8050 |
| [FastAPI](api/fastapi_server.py) | `python -m pip install -e ".[api]"` 후 `python main.py api` | 8000 |
| [React 관리 화면](frontend/) | `frontend/`에서 `npm ci` 후 `npm run dev` | 3000 |
| [WebSocket 브리지](simulation/ws_bridge.py) | `python simulation/ws_bridge.py --drones 50` | 8765 |

FastAPI 관리 화면의 `/ws/telemetry`와 3D 화면의 `ws_bridge`는 별개입니다. 관리 화면은 첫 유효 입력까지 데모를 표시하고 이후에는 외부 입력과 서버가 마지막으로 받은 뒤 지난 시간을 표시합니다. `submitted`는 입력의 출처만 구분합니다. 시나리오와 시뮬레이션 실행에는 `operator` 이상의 계정이 필요합니다([계정 설정](docs/user_manual.md)).

대시보드와 API는 기본으로 이 컴퓨터에서만 열립니다. 로그인이 없는 대시보드를 `--host 0.0.0.0`으로 열면 같은 네트워크의 누구나 조작할 수 있습니다.

Python 모의 비행을 보려면 [로컬 웹 서버](scripts/serve.py)와 브리지를 각각 실행하고, 서버가 출력한 주소에 `?live=1`을 붙입니다. 기본 주소는 `http://127.0.0.1:8123/simulator.html?live=1`입니다. 이때 화면은 Python의 기체 번호(`DR000` 등)를 그대로 쓰며 브라우저 자체 시뮬레이션은 정지합니다.

| 화면 표시 | 의미 |
|---|---|
| `DEMO` | 브라우저의 자체 모의 비행 |
| `WAIT` | Python 연결 중이거나 첫 유효 데이터 대기 |
| `SIM LIVE` | Python 모의 데이터 수신 중 |
| `STALE` | 실제 시간으로 5초 이상 새 유효 데이터가 없어 마지막 상태를 표시 |
| `OFFLINE` | 브리지 연결 종료. 브리지를 확인한 뒤 페이지 새로고침 |

5초는 웹 화면의 갱신 기준입니다. 이 표시로 실제 기체의 통신 상태나 운항 가능 여부를 판단할 수 없습니다.

</details>

<details>
<summary>빠른 검사와 전체 CI</summary>

```sh
python -m pip install -e ".[dev]"
python -m pytest -o addopts="-q" tests/test_flight_safety.py tests/test_scenario_conditions.py   # 회피와 시나리오 (약 1분)
python -m pytest tests/ --ignore=tests/e2e                                                       # 전체 (약 3분)
```

브라우저 시험과 커버리지 기준은 [CI 워크플로](.github/workflows/ci.yml)를 확인하세요. Windows에서 한글이 깨지면 PowerShell에서 `$env:PYTHONUTF8 = "1"`을 설정합니다.

- 웹은 루트에서 `npm install`과 `npm run pw:install`을 실행한 뒤 `python scripts/serve.py --no-browser --port 8123`을 켭니다. 다른 터미널에서 `npm run smoke`, `npm run smoke:bridge`, `npm run smoke:site`를 실행합니다. 서버 포트가 달라지면 `SIM_URL`을 출력된 주소로 설정하세요.
- 데스크톱은 `npm run pack` 후 `npm run smoke:desktop:app`으로 확인합니다. Windows 포터블 빌드는 `node tests/e2e/smoke_desktop_app.mjs --portable`로 검사합니다.

</details>

## 문서와 기여

[![CI](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml/badge.svg?branch=main)][ci]
[![Desktop Build](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml/badge.svg)][desktop]
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![v1.5.0](https://img.shields.io/badge/v1.5.0-00796B)][release]
[![MIT](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

- [사용자 매뉴얼](docs/user_manual.md) · [구조](docs/architecture.md) · [재현성 가이드](docs/REPRODUCIBILITY.md) · [논문 초안](docs/paper/README.md)
- [변경 이력](CHANGELOG.md) · [남은 과제](ROADMAP.md)
- [기여 방법](.github/CONTRIBUTING.md) · [보안 신고](.github/SECURITY.md) · [인용](CITATION.cff) · [코드 라이선스 MIT](LICENSE) · [벤치마크 라이선스 CC BY 4.0](benchmarks/LICENSE)
- [작업 인수인계](docs/handover-claude-code.md)

[home]: https://sun475300-sudo.github.io/swarm-drone-atc/?lang=ko
[signal]: https://sun475300-sudo.github.io/swarm-drone-atc/sky-signal.html?lang=ko
[demo]: https://sun475300-sudo.github.io/swarm-drone-atc/simulator.html
[sea]: https://sun475300-sudo.github.io/swarm-drone-atc/maritime_detection_simulator.html
[release]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/tag/v1.5.0
[webzip]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/download/v1.5.0/SDACS-Simulator-Web-v1.5.0.zip
[linux]: https://github.com/sun475300-sudo/swarm-drone-atc/releases/download/v1.5.0/SDACS-Simulator-1.5.0-x86_64.AppImage
[assets]: https://api.github.com/repos/sun475300-sudo/swarm-drone-atc/releases/tags/v1.5.0
[ci]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml
[desktop]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml
[desktop-run]: https://github.com/sun475300-sudo/swarm-drone-atc/actions/runs/41038538075
