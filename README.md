# SDACS · 군집드론 공역 시뮬레이터

**SDACS로 여러 팀의 드론 일정이 겹치는 구간을 찾고, 가상 기체 수를 바꿔 경고 기록을 비교할 수 있습니다.** SDACS(Swarm Drone Airspace Control System)는 국립목포대학교 드론기계공학과 캡스톤 디자인에서 시작한 연구·교육용 소프트웨어입니다.

[**웹에서 3D 데모 실행**][demo] · [Python 빠른 시작](#python-빠른-시작) · [Linux AppImage][linux] · [웹 ZIP][webzip] · [Windows와 macOS 빌드](#데스크톱-빌드) · [English](README.en.md)

[![CI](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/ci.yml/badge.svg?branch=main)][ci]
[![Desktop Build](https://github.com/sun475300-sudo/swarm-drone-atc/actions/workflows/desktop-build.yml/badge.svg)][desktop]
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)](pyproject.toml)
[![v1.5.0](https://img.shields.io/badge/v1.5.0-00796B)][release]
[![MIT](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

[![SDACS 3D 데모 화면. 중앙에는 가상 공역, 왼쪽에는 시나리오, 오른쪽에는 기체 상태, 하단에는 이벤트 기록이 표시됩니다.](docs/images/auto/sim_swarm_3d.png)][demo]

**처음이라면** [3D 데모][demo]에서 **경로 충돌 (100대)** 시나리오를 선택하고 **시작**을 누르세요. **일시정지**한 뒤 하단 이벤트 기록과 기체 상태를 대조해 보세요. 데모는 브라우저에서 자체 계산합니다.

| 하고 싶은 일 | 시작할 곳 | 확인할 수 있는 것 |
|---|---|---|
| 시연·교육 | [웹 데모][demo] 또는 [로컬 실행](#로컬-웹-실행) | 가상 기체의 움직임과 시간대별 이벤트 |
| 여러 팀의 일정 조정 | [예약 비교 예제](#예약-비교-예제) | 같은 구역의 예약 중복과 마감 초과 여부 |
| 알고리즘 시험 | [Python 빠른 시작](#python-빠른-시작) | 조건별 경고·충돌·완료 구간 수를 담은 JSON |
| 앱 제작·검증 | [데스크톱 빌드](#데스크톱-빌드) · [개발과 검증](#개발과-검증) | 운영체제별 패키지와 회귀 시험 결과 |

> 예약표의 등록 결과와 모의 비행 지표만으로 실제 운항을 승인하거나, 안전성·처리량·법규 적합성을 판정할 수 없습니다. 실기체 연동과 현장 실증은 별도 검증이 필요합니다.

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

| 비교안 | A팀 점검 | B팀 촬영 | 중복 | B팀 예약 | B팀 마감 |
|---|---|---|---:|---|---|
| 원안 | 09:00–09:20 | 09:10–09:25 | 10분 | 거절 | 기한 내 |
| 촬영 연기 | 09:00–09:20 | 09:25–09:40 | 0분 | 가능 | 10분 초과 |
| 순서 변경 | 09:20–09:40 | 09:00–09:15 | 0분 | 가능 | 기한 내 |

촬영을 미루면 마감에 늦습니다. 순서를 바꾸면 두 작업 시간을 유지할 수 있습니다. 이때 B팀은 10분 일찍, A팀은 20분 늦게 시작할 수 있어야 합니다. A팀 마감은 따로 두지 않았습니다.

<details>
<summary>Python으로 세 가지 안 검산하기</summary>

저장소 루트에서 아래 코드를 실행합니다. 입력은 09:00부터 지난 분이며 [예약 모듈](simulation/airspace_reservation.py)에는 초로 변환해 전달합니다. 반환값은 중복 시간(분), B팀 등록 여부, 마감 초과 시간(분) 순입니다. 중복 시간과 마감은 거절된 신청까지 원래 시간표를 기준으로 예제에서 계산합니다.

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

모듈은 같은 기체 번호를 건너뛰고, 종료와 시작 시각이 맞닿으면 중복으로 세지 않습니다. 우선순위는 숫자가 작을수록 높습니다. 예를 들어 기존 예약이 `4`이고 새 신청이 `2`라면, 둘이 겹칠 때 새 신청이 기존 예약을 취소할 수 있습니다.

전체 신청서에서 중복을 찾을 때는 각 쌍을 새 예약표에서 비교하세요. 순차 등록에서 거절된 신청은 다음 검사에 남지 않습니다. 작업 10건의 전체 조합은 45쌍입니다.

</details>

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

`results/run20.json`과 `results/run50.json`에서 아래 네 항목을 함께 확인하세요. [커밋 94985570][commit]의 [자동 시험 예시][example-run]는 난수 시드 42, 모의 시간 60초, 기체 수별 1회 실행한 기록입니다.

| [JSON 지표](simulation/analytics.py) | 의미 | 20대 | 50대 |
|---|---|---:|---:|
| `conflicts_total` | 잠재적 경로 충돌 감지 기록 | 49 | 229 |
| `near_miss_count` | 근접 경고 | 0 | 4 |
| `collision_count` | 모의 충돌 | 0 | 0 |
| `completed_legs` | 완료한 비행 구간 | 0 | 0 |

한 상황이 여러 번 감지될 수 있습니다. 두 시험 모두 완료한 구간이 없어 이 결과만으로 적정 운용 대수나 시간당 배송량을 정할 수 없습니다. 다음 시험에서는 실행 시간을 늘리고 시드를 바꿔 완료 구간과 경고를 다시 비교하세요.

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

소스가 있으면 저장소 루트에서 `python scripts/serve.py`를 실행하세요. [로컬 서버](scripts/serve.py)가 브라우저를 열고 주소를 출력합니다. 기본 포트는 `8123`이며 이미 사용 중이면 다음 빈 포트를 찾습니다. 종료는 `Ctrl+C`입니다. [해양 시뮬레이터][sea]는 `python scripts/serve.py --page maritime`로 실행합니다.

[웹 ZIP][webzip]을 받았다면 압축을 풀고 `simulator/` 폴더 안에서 `python -m http.server 8080 --bind 127.0.0.1`을 실행한 뒤 [로컬 화면](http://127.0.0.1:8080/simulator.html)을 여세요. HTML 파일을 직접 열면 브라우저가 3D 모듈을 차단할 수 있습니다.

<details>
<summary>v1.5.0 웹 ZIP의 SHA-256 확인</summary>

[릴리스 설명][release]에 적힌 값과 [GitHub 파일 메타데이터][assets]의 값이 다릅니다. 2026-12-16에 내려받은 `SDACS-Simulator-Web-v1.5.0.zip`의 SHA-256은 파일 메타데이터와 일치했습니다.

```text
b035348e4af60d21392ebb9149e7b71dd4b7a8395d783890b6a07df1e0e3a8d2
```

버전 재현이 필요하면 사용할 커밋을 고정하고 `python scripts/build_simulator.py`로 `build/simulator/`를 생성하세요.

</details>

## 데스크톱 빌드

[공개 릴리스 v1.5.0][release]에는 웹 ZIP과 [Linux x64 AppImage][linux]가 있습니다. [세 운영체제의 빌드 기록][desktop-run]에서 Windows와 macOS 패키지 생성 결과도 볼 수 있습니다. 두 패키지는 소스에서 직접 빌드합니다. Windows 개발 빌드는 서명되지 않았으며 macOS 실기기 설치와 공증은 추가 확인이 필요합니다.

```sh
chmod +x SDACS-Simulator-1.5.0-x86_64.AppImage
./SDACS-Simulator-1.5.0-x86_64.AppImage
```

직접 빌드하려면 [데스크톱 CI](.github/workflows/desktop-build.yml)와 같은 Node.js 22 환경에서 저장소 루트의 `npm install`을 먼저 실행합니다. 잠금 파일은 `frontend/`에만 있습니다. [빌드 명령](package.json)은 대상 운영체제에서 실행합니다.

| 운영체제 | 명령 | `dist-desktop/`에 생성되는 파일 |
|---|---|---|
| Windows x64 | `npm run dist:win` | NSIS 설치형 `*-x64.exe`와 `*-portable.exe` |
| Linux | `npm run dist:linux` | AppImage |
| macOS | `npm run dist:mac` | DMG |

기본 Electron 앱은 브라우저 시뮬레이션을 포함합니다. Windows에서 Python 백엔드까지 포함하려면 [PowerShell 빌드 스크립트](scripts/build_desktop.ps1)의 `-IncludePython` 옵션을 확인하세요.

## 개발과 검증

[Python 엔진](simulation/simulator.py)은 SimPy로 모의 비행을 실행하고 [통계 모듈](simulation/analytics.py)이 결과를 집계합니다. [웹 원본](swarm_3d_simulator.html)은 Three.js로 별도 실행됩니다. 웹 파일을 수정한 뒤에는 `python scripts/build_simulator.py`로 배포 사본을 갱신합니다.

<details>
<summary>대시보드, API, WebSocket 연동</summary>

| 구성 요소 | 실행 | 기본 포트 |
|---|---|---:|
| [Dash 대시보드](visualization/) | `python main.py visualize --drones 30` | 8050 |
| [FastAPI](api/fastapi_server.py) | `python -m pip install -r requirements.txt` 후 `python main.py api --host 127.0.0.1` | 8000 |
| [React 관리 화면](frontend/) | `frontend/`에서 `npm ci` 후 `npm run dev` | 3000 |
| [WebSocket 브리지](simulation/ws_bridge.py) | `python simulation/ws_bridge.py --drones 50` | 8765 |

브리지와 로컬 웹 서버를 서로 다른 터미널에서 실행하고 웹 주소 뒤에 `?live=1`을 붙입니다. Python과 웹의 기체 번호 형식이 다르므로(`DR000`, `DR-001`) 연결 후 각 기체의 상태가 제대로 반영되는지 따로 확인하세요.

</details>

<details>
<summary>빠른 검사와 전체 CI</summary>

```sh
python -m pip install -e ".[dev]"
python -m pytest -o addopts="-q" tests/test_main_cli.py tests/test_scenario_runner.py tests/test_analytics.py tests/test_ws_bridge.py tests/test_phase76_91.py::TestAirspaceReservation
python scripts/build_simulator.py --check
```

위 명령은 선택한 테스트만 실행합니다. 전체 회귀 검사와 커버리지 기준은 [CI 워크플로](.github/workflows/ci.yml)를 확인하세요. Windows에서 한글이 깨지면 PowerShell에서 `$env:PYTHONUTF8 = "1"`을 설정합니다.

- 웹은 루트에서 `npm install`과 `npm run pw:install`을 실행한 뒤 `python scripts/serve.py --no-browser --port 8123`을 켭니다. 다른 터미널에서 `npm run smoke`를 실행합니다. 서버 포트가 달라지면 `SIM_URL`을 출력된 주소로 설정하세요.
- 데스크톱은 `npm run pack` 후 `npm run smoke:desktop:app`으로 확인합니다. Windows 포터블 빌드는 `node tests/e2e/smoke_desktop_app.mjs --portable`로 검사합니다.

</details>

## 문서와 기여

- [문서 색인](docs/INDEX.md) · [아키텍처](docs/architecture.md) · [재현성 가이드](docs/REPRODUCIBILITY.md) · [연구 자료](docs/paper/contribution_outline.md)
- [산학 협력](docs/track_f/README.md) · [실증 준비 목록](docs/EXTERNAL_EXECUTION_CHECKLIST.md) · [로드맵](ROADMAP.md) · [버전](VERSION.md)
- [기여 방법](CONTRIBUTING.md) · [보안 신고](SECURITY.md) · [인용](CITATION.cff) · [코드 라이선스 MIT](LICENSE) · [벤치마크 라이선스 CC BY 4.0](benchmarks/LICENSE)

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
