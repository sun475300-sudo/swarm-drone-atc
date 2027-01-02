# SDACS · 군집 드론 공역 관제 시뮬레이터

**한국어** · [English](README.en.md) · [소개 사이트][home] · [시작하기](#시작하기) · [사용자 매뉴얼](docs/user_manual.md) · [문서 안내](docs/README.md) · [검증 결과](docs/validation/run-report.md)

SDACS는 여러 드론이 같은 구역을 쓸 때 **비행 일정이 겹치는지** 확인합니다. 모의 비행에서는 기체 수에 따라 **근접 경고 횟수**가 어떻게 달라지는지 비교할 수 있습니다.

SDACS(Swarm Drone Airspace Control System)는 연구·교육용 시뮬레이터입니다. 국립목포대학교 드론기계공학과 캡스톤 디자인에서 시작했습니다.

## 시작하기

| 실행할 도구 | 사용 방법 | 확인할 내용 |
|---|---|---|
| [예약 비교][signal] | 브라우저에서 **원안 → 촬영 연기 → 촬영 먼저** 선택 | 예약이 겹치지 않아도 촬영 마감을 넘기는 경우 |
| [3D 모의 비행][demo] | **경로 충돌 (100대)** 선택 후 **시작 → 일시정지** | 기체별 상태와 이벤트 기록 |
| [Python 실험](#python-빠른-시작) | 같은 시드로 20대와 50대를 각각 60초씩 실행 | 이륙 횟수와 위험 기록의 차이 |

예약 비교와 3D 모의 비행은 설치 없이 브라우저에서 열립니다. Python 실험은 별도 엔진으로 실행합니다.

[예약 예제](#예약-비교-예제) · [로컬 웹 실행](#로컬-웹-실행) · [데스크톱 빌드](#데스크톱-빌드) · [개발과 검증](#개발과-검증)

> 예약 결과와 모의 비행 지표만으로 실제 운항을 승인할 수 없습니다. 안전성·처리량·법규 적합성은 별도로 확인해야 합니다. 실기체 연동과 [현장 실증](docs/validation/field-trial.md)도 추가 검증이 필요합니다.

[![SDACS 3D 데모 화면. 중앙에는 가상 공역, 왼쪽에는 시나리오, 오른쪽에는 기체 상태, 하단에는 이벤트 기록이 표시됩니다.](docs/images/auto/sim_swarm_3d.png)][demo]

<details>
<summary>관제 원리와 브라우저 데모의 범위</summary>

관제 프로그램은 가상 드론의 이륙 요청을 받아 경로를 배정합니다. 두 기체가 가까워질 것으로 예상되면 한 기체에 [고도 변경이나 선회](docs/architecture.md#충돌-회피)를 권고합니다.

![관제가 드론을 안내하는 순서](docs/images/how-it-works-ko.svg)

[브라우저 데모](docs/simulator.html)는 Three.js로 실행됩니다. [Python 엔진](simulation/simulator.py)은 SimPy로 비행을 모의하고 [통계 모듈](simulation/analytics.py)이 결과를 집계합니다.

브라우저의 경로 충돌 시나리오에는 100대가 등장합니다. [Python 시나리오](config/scenario_params/route_conflict.yaml)에서는 48대가 24쌍으로 만납니다. Python의 기체를 화면에 표시하려면 [개발과 검증](#개발과-검증)의 WebSocket 연동 절차를 따르세요.

</details>

## 예약 비교 예제

[하늘의 신호등][signal]에서 두 팀의 시간표를 바꿔 보세요. 점검팀 A는 20분, 촬영팀 B는 15분 동안 같은 구역과 고도대를 사용합니다. **촬영 마감은 09:30**이고 점검 마감은 없습니다. 두 기체의 예약 우선순위는 같습니다. 비행 순서와 관계없이 A팀의 예약을 먼저 등록합니다.

| 일정 신호 | 비교안 | A팀 점검 | B팀 촬영 | 중복 | B팀 예약 | B팀 마감 |
|---|---|---|---|---:|---|---|
| 🔴 빨강 · RED | 원안 | 09:00–09:20 | 09:10–09:25 | 10분 | 거절 | 기한 내 |
| 🟡 노랑 · AMBER | 촬영 연기 | 09:00–09:20 | 09:25–09:40 | 0분 | 가능 | 10분 초과 |
| 🟢 초록 · GREEN | 촬영 먼저 | 09:20–09:40 | 09:00–09:15 | 0분 | 가능 | 기한 내 |

**촬영을 먼저 하면 두 팀의 예약 시간이 겹치지 않고 마감도 지킵니다.** 원안보다 B팀이 10분 일찍, A팀이 20분 늦게 시작할 수 있어야 합니다. **초록 표시는 실제 비행 허가를 의미하지 않습니다.**

<details>
<summary>내 컴퓨터에서 시간표 바꾸기 및 일정 10건 대조</summary>

Python 3.10 이상으로 저장소 루트에서 실행하세요. [예제](examples/sky_signal.py)는 표준 라이브러리와 [예약 모듈](simulation/airspace_reservation.py)만 사용합니다.

```sh
python -m examples.sky_signal --html build/sky-signal.html
```

터미널에 세 결과가 출력됩니다. 생성된 `build/sky-signal.html`을 직접 열어 두 팀의 시작 시각을 5분 단위로 바꾸세요. 90개 조합을 미리 계산하므로 서버 연결이 필요 없습니다.

**일정 10건을 한 번에 대조하기**

```sh
python -m examples.check_schedule docs/validation/sample-schedule.csv --reference docs/validation/sample-reference.csv --output build/pairs.csv
```

합성 일정 10건의 **45쌍 중 6쌍은 겹치고 39쌍은 겹치지 않습니다.** 결과를 저장할 `build/pairs.csv`가 이미 있으면 새 경로를 지정하세요. [빈 검토표 만들기](docs/validation/README.md) · [누락과 오경보 판정](docs/validation/field-trial.md)

</details>

<details>
<summary>예약 판정 기준과 예외</summary>

- **예약 시간** — 예약은 시작 시각을 포함하고 종료 시각을 제외합니다. 앞 예약이 끝나는 순간 다음 예약이 시작되면 두 시간은 겹치지 않습니다. 같은 기체 번호끼리는 비교하지 않습니다.
- **등록 순서** — 새 예약표에 A팀부터 등록합니다. B팀 예약이 거절돼도 신청 시각을 기준으로 중복 시간과 마감 초과 시간을 각각 계산합니다.
- **우선순위** — 숫자가 작을수록 우선합니다. 우선순위가 `2`인 새 신청은 우선순위가 `4`인 기존 예약과 겹치면 그 예약을 취소할 수 있습니다. 예약표가 가득 찼을 때는 취소됐거나 대체할 수 있는 자리가 있어야 합니다.
- **전체 비교** — 순서대로 등록하면 거절된 신청은 다음 검사에서 빠집니다. 모든 중복을 찾으려면 신청 두 건마다 새 예약표를 사용하세요.

</details>

## Python 빠른 시작

[Git](https://git-scm.com/downloads)과 [Python 3.10 이상](https://www.python.org/downloads/)을 준비하세요. [자동 검사](.github/workflows/ci.yml)에서는 [지원 버전](pyproject.toml) 중 3.10, 3.11, 3.12를 사용합니다.

```sh
git clone https://github.com/sun475300-sudo/swarm-drone-atc.git
cd swarm-drone-atc
python -m venv .venv
```

가상 환경을 활성화한 뒤 패키지를 설치하고 두 조건을 실행합니다. 출력 파일을 보관하려면 다시 실행할 때 `--output` 경로를 바꾸세요.

- Windows PowerShell — `.\.venv\Scripts\Activate.ps1`
- macOS·Linux — `source .venv/bin/activate`

```sh
python -m pip install -e .
python main.py simulate --duration 60 --drones 20 --seed 42 --output results/run20.json
python main.py simulate --duration 60 --drones 50 --seed 42 --output results/run50.json
```

### 60초 실행 결과 읽기

`results/run20.json`과 `results/run50.json`을 열어 아래 표와 비교하세요. 표는 Python 3.12에서 시드 42로 각 조건을 한 번씩 실행한 [측정 결과](docs/validation/run-report.md)입니다.

| [JSON 지표](simulation/analytics.py) | 의미 | 20대 | 50대 |
|---|---|---:|---:|
| `departures` | 승인 후 이륙 | 19 | 47 |
| `conflicts_total` | 위험 예측과 분리 기준 위반 기록 | 1 | 62 |
| `near_miss_count` | 근접 경고 | 0 | 0 |
| `collision_count` | 모의 충돌 기록 | 0 | 0 |
| `completed_legs` | 완료한 비행 구간 | 0 | 0 |
| `route_efficiency_mean` | 완료 구간의 평균 경로 효율 | `null` | `null` |

50대 중 47대가 이륙했고 3대는 지상에 남았습니다. 같은 상황이 여러 번 기록될 수 있습니다. 위험 기록 62건이 각각 다른 상황을 뜻하지는 않습니다. 두 조건 모두 완료 구간이 없어 경로 효율은 `null`입니다. 각 항목의 계산 방법은 [지표별 집계 기준](docs/user_manual.md#결과-읽기)을 참고하세요.

<details>
<summary>600초 반복 시험에서 회피 기능 수정 전후 비교</summary>

2026년 12월에 회피 기능을 수정하기 전과 후를 비교했습니다. 각 조건에서 시드 5개(42, 7, 13, 1, 2)로 600초씩 실행한 평균입니다. [재현 방법](docs/REPRODUCIBILITY.md#모의-비행)에서 시드별 실행 명령을 확인하세요.

| 600초 평균 | 20대 | 50대 | 100대 |
|---|---:|---:|---:|
| 모의 충돌 기록 (수정 전 → 수정 후) | 2.4 → **0** | 5.8 → **0** | 23.6 → **0** |
| 근접 경고 (수정 전 → 수정 후) | 7.4 → **0** | 55.0 → **0** | 50.8 → **0.2** |
| 완료 구간 (수정 전 → 수정 후) | 11.2 → 11.2 | 28.2 → 26.2 | 54.8 → 52.4 |

100대 조건에서는 모의 충돌이 줄면서 완료한 구간 수도 줄었습니다.

2027년 1월에는 기체마다 내릴 자리를 따로 배정하고, 여러 기체가 한 점에서 만날 때의 회피 규칙을 고쳤습니다. 같은 시드 5개로 다시 재면 모의 충돌은 200대에서 평균 2.0건에서 0건으로, 240대에서 2.4건에서 0건으로 줄었습니다. 충돌이 완전히 없어진 것은 아닙니다. 시드를 늘리면 100대에서 25회에 2건, 200대에서 15회에 1건이 나왔습니다. [시나리오별 결과와 한계](docs/validation/run-report.md)를 함께 확인하세요.

</details>

<details>
<summary>시나리오 반복 실행과 벤치마크</summary>

```sh
python main.py scenario --list
python main.py scenario weather_disturbance --runs 3 --seed 42 --duration 120
python main.py benchmark --scenario 01_corridor_crossing --method sdacs_hybrid --seed 0 --output results/bench.json
```

[시나리오 실행기](simulation/scenario_runner.py)는 [YAML 설정](config/scenario_params/)을 읽고 기본 시드에서 실행별 시드를 생성합니다. [벤치마크](benchmarks/README.md)는 별도의 시나리오와 비교 방법을 사용합니다. 예제의 [`sdacs_hybrid`](benchmarks/baselines/README.md)는 출발 시차와 인공 퍼텐셜 필드(APF) 회피를 조합한 간소화 모델입니다. 전체 명령은 `python main.py --help`, 세부 옵션은 `python main.py scenario --help`로 확인할 수 있습니다.

</details>

## 로컬 웹 실행

저장소 루트에서 `python scripts/serve.py`를 실행하세요. Windows에서는 [RUN_SIMULATOR.bat](scripts/RUN_SIMULATOR.bat)을 더블클릭해도 됩니다.
[로컬 서버](scripts/serve.py)가 브라우저를 열고 주소를 표시합니다. 기본 포트 `8123`이 사용 중이면 다음 빈 포트를 찾습니다. 종료하려면 `Ctrl+C`를 누르세요.

<details>
<summary>해양 시뮬레이터와 웹 ZIP 실행 방법</summary>

[해양 시뮬레이터][sea]는 저장소 루트에서 `python scripts/serve.py --page maritime`로 실행하세요.

[웹 ZIP][webzip]을 받았다면 압축을 풀고 `simulator/` 폴더 안에서 `python -m http.server 8080 --bind 127.0.0.1`을 실행한 뒤 [로컬 화면](http://127.0.0.1:8080/simulator.html)을 여세요. HTML 파일을 직접 열면 브라우저가 3D 모듈을 차단할 수 있습니다.

**v1.5.0 웹 ZIP 확인**

[릴리스 설명][release]에 적힌 값과 [GitHub 파일 메타데이터][assets]의 값이 다릅니다. 2026-12-16에 내려받은 `SDACS-Simulator-Web-v1.5.0.zip`의 SHA-256은 파일 메타데이터와 일치했습니다.

```text
b035348e4af60d21392ebb9149e7b71dd4b7a8395d783890b6a07df1e0e3a8d2
```

</details>

## 데스크톱 빌드

[릴리스 v1.5.0][release]에서 웹 ZIP과 [Linux x64 AppImage][linux]를 받을 수 있습니다. Windows와 macOS에서는 소스에서 직접 빌드하세요. [세 운영체제의 빌드 기록][desktop-run]에서 패키지 생성 결과를 확인할 수 있습니다.

<details>
<summary>Linux AppImage 실행과 운영체제별 소스 빌드</summary>

```sh
chmod +x SDACS-Simulator-1.5.0-x86_64.AppImage
./SDACS-Simulator-1.5.0-x86_64.AppImage
```

소스 빌드에는 Node.js 22.12 이상과 pnpm이 필요합니다. 대상 운영체제에서 저장소 루트로 이동한 뒤 `pnpm install`을 실행하세요. 설치 스크립트 승인 요청이 나타나면 [배포 안내](docs/RELEASE_GUIDE.md#데스크톱-앱)를 확인하세요.

| 운영체제 | 명령 | `dist-desktop/`에 생성되는 파일 |
|---|---|---|
| Windows x64 | `pnpm run dist:win` | NSIS 설치형 `*-x64.exe`와 `*-portable.exe` |
| Linux | `pnpm run dist:linux` | AppImage |
| macOS | `pnpm run dist:mac` | DMG |

Windows 개발 빌드는 서명되지 않았습니다. macOS 실기기 설치와 공증은 추가 확인이 필요합니다.

기본 Electron 앱은 브라우저 시뮬레이션을 포함합니다. Windows에서 Python 백엔드까지 포함하려면 [PowerShell 빌드 스크립트](scripts/build_desktop.ps1)의 `-IncludePython` 옵션을 확인하세요.

[데스크톱 CI](.github/workflows/desktop-build.yml)는 Node.js 22 계열을 사용합니다. [package.json](package.json)은 Electron 45 계열의 버전을 고정합니다. 저장소에 포함된 잠금 파일은 `frontend/package-lock.json`입니다. 로컬 빌드는 기존 v1.5.0 배포 파일에 영향을 주지 않습니다.

</details>

## 개발과 검증

| 작업 | 원본과 실행 위치 |
|---|---|
| 실행과 설정 | [명령행](main.py) · [일정 예제](examples/) · [시나리오](config/) |
| 관제와 집계 | [관제 모듈](src/airspace_control/) · [모의 비행](simulation/) · [테스트](tests/) |
| 웹과 데스크톱 | [소개 사이트](docs/index.html) · [3D 원본](docs/simulator.html) · [앱](desktop/) |
| 배포와 검증 | [배포 안내](docs/RELEASE_GUIDE.md) · [Docker](docker/README.md) · [점검 보고서](docs/validation/run-report.md) |

`docs/`의 내용은 소개 사이트에 그대로 공개됩니다. 웹 화면은 해당 폴더의 원본에서 수정하세요.

<details>
<summary>Python, React, 브라우저와 데스크톱 검사</summary>

```sh
python -m pip install -e ".[dev]"
python -m pytest -o addopts="-q" tests/test_flight_safety.py tests/test_scenario_conditions.py  # 회피와 시나리오 (약 1분)
python -m pytest tests/ --ignore=tests/e2e  # 브라우저 제외 (약 3분)
```

시험 범위는 [브라우저 검사](.github/workflows/sim-smoke.yml)와 [Python 커버리지 기준](.github/workflows/ci.yml)을 확인하세요. Windows에서 한글이 깨지면 PowerShell에서 `$env:PYTHONUTF8 = "1"`을 설정합니다.

- React 관리 화면은 `frontend/`에서 `pnpm install` 후 `pnpm test`로 검사합니다.
- 브라우저를 검사하려면 저장소 루트에서 `pnpm install --ignore-scripts`와 `pnpm run pw:install`을 실행합니다. `python scripts/serve.py --no-browser --port 8123`으로 서버를 켜고 다른 터미널에서 `pnpm run smoke`, `pnpm run smoke:bridge`, `pnpm run smoke:site`를 실행하세요.
- 포트를 바꾸면 `smoke`와 `smoke:bridge`에는 `SIM_URL`로 `simulator.html`의 전체 주소를 지정합니다. `smoke:site`에는 `SDACS_SITE_URL`로 사이트 루트 주소를 지정하세요. [포트 설정 예시](docs/validation/run-report.md#브라우저-검사)
- 데스크톱은 `pnpm run pack` 후 `pnpm run smoke:desktop:app`으로 확인합니다. Windows 포터블 빌드는 `node tests/e2e/smoke_desktop_app.mjs --portable`로 검사합니다.

</details>

<details>
<summary>대시보드, API, WebSocket 연동</summary>

| 구성 요소 | 실행 | 기본 포트 |
|---|---|---:|
| [Dash 대시보드](visualization/) | `python main.py visualize --drones 30` | 8050 |
| [FastAPI](api/fastapi_server.py) | `python -m pip install -e ".[api]"` 후 `python main.py api` | 8000 |
| [React 관리 화면](frontend/) | `frontend/`에서 `pnpm install` 후 `pnpm run dev` | 3000 |
| [WebSocket 브리지](simulation/ws_bridge.py) | `python simulation/ws_bridge.py --drones 50` | 8765 |

FastAPI 관리 화면의 `/ws/telemetry`와 3D 화면의 `ws_bridge`는 별개입니다. 관리 화면은 첫 유효 입력이 들어올 때까지 데모를 보여 줍니다. 이후에는 외부 입력과 마지막 수신 이후 경과 시간을 표시합니다. `submitted`는 입력의 출처만 구분합니다. 시나리오와 시뮬레이션을 실행하려면 [계정 설정](docs/user_manual.md)에서 `operator` 이상의 권한을 확인하세요.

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
<summary>업종별 활용 예시</summary>

| 분야 | 담당자가 검토할 질문 | 시범 적용 때 만들 자료 |
|---|---|---|
| 시설 점검 | 앞선 점검이 10분 연장되면 어느 팀과 다시 협의해야 할까? | 시간대별 중복 목록 |
| 건설·측량 | 촬영과 측량의 순서를 바꿔 마감을 지킬 수 있을까? | 변경 전후 작업표 |
| 배송·물류 | 어느 모의 조건에서 근접 경고가 나타났을까? | 후속 시험에 사용할 혼잡 조건 |
| 제조·관제 소프트웨어 | 업데이트 전후 같은 입력에서 경고 기록이 달라졌을까? | 재현 가능한 회귀 시험 목록 |
| 교육 | 같은 장면에서 훈련생들은 어떤 기체를 먼저 확인했을까? | 이벤트 기록을 활용한 토론 자료 |
| 공공 실증 | 신청 구역과 시간이 겹치는 업체는 어디일까? | 이용 일정 협의 목록 |

위 자료는 담당자가 시험 결과를 해석해 만드는 예입니다. 현장 지도, 주문 내역, 사내 일정표의 자동 연동은 별도 개발 범위입니다.

</details>

## 문서와 기여

[![CI](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml/badge.svg?branch=main)][ci]
[![Desktop Build](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml/badge.svg)][desktop]
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![v1.5.0](https://img.shields.io/badge/v1.5.0-00796B)][release]
[![MIT](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

[문서 안내](docs/README.md) · [보고서](docs/report/) · [발표 자료](docs/presentation/README.md) · [2026-12-24 정리 전 파일](https://github.com/sun475300-sudo/swarm-drone-atc/tree/ea22448cfea4354df365bc119278eb62032c5069)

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
