# SDACS 사용자 매뉴얼

[설치](#설치) · [명령](#명령) · [결과 읽기](#결과-읽기) · [시나리오](#시나리오) · [설정](#설정) · [대시보드와 웹 API](#대시보드와-웹-api) · [문제 해결](#문제-해결)

브라우저에서 체험하려면 [3D 데모](https://sun475300-sudo.github.io/swarm-drone-atc/simulator.html)를 여세요. 기체 수와 시드를 정해 결과를 파일로 저장하려면 아래 절차로 Python 실행 환경을 준비하세요. 관제 방식은 [시스템 구조](architecture.md), 기존 측정값은 [실행 점검 보고서](validation/run-report.md)에서 확인할 수 있습니다.

## 설치

Python 3.10 이상이 필요합니다. 그래픽카드는 없어도 됩니다.

```sh
git clone https://github.com/sun475300-sudo/swarm-drone-atc.git
cd swarm-drone-atc
python -m venv .venv
```

가상 환경을 활성화하세요. Windows PowerShell에서는 `.\.venv\Scripts\Activate.ps1`, macOS와 Linux에서는 `source .venv/bin/activate`를 실행합니다. 이어서 기본 패키지를 설치하고 20대로 시험합니다.

```sh
python -m pip install -e .
python main.py simulate --drones 20 --duration 60 --seed 42 --output results/run20.json
```

실행을 마치면 [결과 읽기](#결과-읽기)를 참고해 `results/run20.json`을 확인하세요. 기존 파일을 보관하려면 `--output`에 새 경로를 지정하세요.

| 추가 기능 | 설치 |
|---|---|
| 웹 API | `python -m pip install -e ".[api]"` |
| 개발과 시험 | `python -m pip install -e ".[dev]"` |
| 실기체 연결 | `python -m pip install -e ".[hardware]"` |
| GPU 성능 비교 | `python -m pip install -e ".[gpu]"` |

브라우저 시뮬레이터만 쓴다면 Python 패키지를 설치하지 않고 `python scripts/serve.py`를 실행해도 됩니다.
Windows에서는 [scripts/RUN_SIMULATOR.bat](../scripts/RUN_SIMULATOR.bat)을 더블클릭하세요.

## 명령

모든 명령은 저장소 루트에서 `python main.py <명령>`으로 실행합니다. 세부 옵션은 `--help`로 확인합니다.

| 명령 | 용도 | 기본값과 선택 옵션 |
|---|---|---|
| `simulate` | 한 번 모의 비행 | `--drones 100` `--duration 600` `--seed 42` · `--output 파일.json`을 지정할 때만 저장 |
| `scenario` | 정해진 상황 실행 | `--list`로 목록 확인 · `<이름> --runs 1 --seed 42` · `--duration` 생략 시 시나리오 설정 적용 |
| `monte-carlo` | 조건을 바꿔 가며 반복 | `--mode quick`(80회) · `full`(38,400회) |
| `visualize` | 3D 대시보드 | `--drones 30` `--host 127.0.0.1` `--port 8050` |
| `visualize-3d` | 브라우저 시뮬레이터 | 없음 |
| `benchmark` | 회피 방법 비교 | `--scenario` 필수(예시 `01_corridor_crossing`) · 기본값 `--method sdacs_hybrid --seed 0` |
| `api` | 웹 API 서버 | `--host 127.0.0.1` `--port 8000` |

`monte-carlo --mode full`은 설계만 되어 있고 전체를 실행한 기록은 없습니다. 100대·600초 한 번에 약 40초가 걸리므로
먼저 `quick`으로 시간을 가늠하세요.

벤치마크의 `sdacs`는 실제 관제 엔진을, `sdacs_hybrid`는 시차 출발과 APF 회피를 조합해 비교하는 간소화 모델을 실행합니다. `vo`는 속도 장애물 규칙을 사용합니다.
`orca`는 `pip install pyrvo`가 필요합니다. 설치하지 않으면 회피 없이 직진하고 결과의 `method`에 `straight_line`이 적힙니다. `cbs`가 충돌 없는
계획을 찾지 못하면 `no_plan`이 적힙니다. [비교 방법별 구현 범위](../benchmarks/baselines/README.md)를 먼저 확인하세요.

### 결과 읽기

[Python 엔진](../simulation/simulator.py)은 비행 중인 두 기체의 3차원 거리를 1초마다 확인합니다. 아래는 기본 설정의 [집계 기준](../simulation/analytics.py)입니다. 같은 기체 쌍이 여러 초 동안 가까이 있으면 한 상황에서 여러 건이 기록됩니다.

| 항목 | 뜻 |
|---|---|
| `departures` | 이륙 횟수 |
| `collision_count` | 두 기체의 거리가 5 m 미만인 모의 충돌 기록 수 |
| `near_miss_count` | 거리가 5 m 이상 10 m 미만인 근접 기록 수 |
| `conflicts_total` | 관제의 위험 예측과 분리 기준 위반 기록의 합. 거리 검사에서는 충돌·근접을 제외하고 거리 50 m 미만이면서 고도 차가 15 m 미만인 경우를 집계 |
| `conflict_resolution_rate_pct` | `100 × (1 − 충돌 건수 / (위험 건수 + 충돌 건수))`. 분모가 0이면 JSON에 `null`로 표시. 값이 높아도 개별 회피 성공 여부를 알 수 없으므로 충돌 건수와 함께 확인 |
| `completed_legs` | 경로 효율 집계에 포함한 완료 구간 수 |
| `route_efficiency_mean` | 구간별 비행 거리를 출발지와 목적지 사이의 직선거리로 나눈 값의 평균. 완료 구간이 없으면 `null` |
| `null` 또는 `N/A` | 측정 자료 부족 또는 계산 불가. 평균을 낼 때 0으로 바꾸지 않도록 주의 |

## 시나리오

[시나리오별 YAML 파일](../config/scenario_params/)에서 조건을 확인하세요. 예를 들어 다음 명령은 경로 충돌 시나리오를 세 번 실행합니다. 기본 시드 42에서 각 실행에 쓸 시드를 생성합니다.

```sh
python main.py scenario route_conflict --runs 3 --seed 42
```

[실행 점검 보고서](validation/run-report.md)의 시나리오 표에는 실행 순서대로 세 번의 측정값이 있습니다.

| 이름 | 기체 | 상황 |
|---|---:|---|
| `nominal_baseline` | 10 | 비교 기준이 되는 저밀도 운항 |
| `high_density` | 100 | 분당 평균 20대가 첫 이륙을 요청하는 고밀도 교통 |
| `mass_takeoff` | 100 | 5개 이착륙장에서 첫 1분에 이륙 요청이 집중됨 |
| `multi_city` | 240 | 세 도시 분량을 한 공역에서 운항, 바람 포함 |
| `route_conflict` | 48 | 정면·직각·합류·추월로 만나는 24쌍 |
| `swarm_autonomous_no_preplan` | 20 | 경로를 미리 짜지 않고 비행 중에 회피 |
| `weather_disturbance` | 100 | 평균 7.6 m/s, 최대 12.6 m/s 바람과 돌풍 |
| `emergency_failure` | 80 | 3~7분 사이에 약 5%가 고장 |
| `comms_loss` | 50 | 1~10기의 통신이 30~180초 끊김 |
| `adversarial_intrusion` | 50 | 5분 뒤 미등록 기체 3기가 허가 없이 이륙 |

새 시나리오는 파일을 복사해 고치면 `scenario --list`에 나타납니다. 지원하지 않는 항목을 적으면 실행하지 않고 이름을 알려 줍니다.
판정 기준인 `success_criteria`를 설정한 경우에만 실행 결과에 `acceptance`가 나옵니다. 명령행에서는 충족을 `True`, 미달을 `False`, 판정 불가를 `None`으로 표시합니다.

## 설정

[기본 설정 파일](../config/default_simulation.yaml)과 [관제 코드](../src/airspace_control/controller/airspace_controller.py)에서 자주 확인하는 항목입니다.

| 항목 | 기본값 | 설명 |
|---|---:|---|
| `airspace.bounds_km` | 가로·세로 각각 ±5 km | 기본 수평 공역은 10 km × 10 km. 범위를 줄이면 이착륙장 배치도 좁아짐 |
| `separation_standards.lateral_min_m` | 50 m | 수평 분리 기준 |
| `separation_standards.vertical_min_m` | 15 m | 수직 분리 기준 |
| `separation_standards.conflict_lookahead_s` | 90초 | 느리게 가까워지는 쌍을 미리 보는 최대 시간 |
| `drones.launch_spacing_m` | 75 m | 이착륙장 안의 대기 간격과 착륙 자리 간격 |
| `controller.clearance_timeout_s` | 300초 | 허가 요청의 유효 시간 |
| `controller.plan_routes` | `true` | 설정 파일에서 생략하면 관제 코드가 경로를 계획함. `false`로 지정하면 목적지만 배정 |

## 대시보드와 웹 API

`visualize`는 명령행과 같은 엔진을 실시간으로 보여 줍니다. 시나리오를 고르고 **시작**을 누르면 그 조건이 적용됩니다.

`api`는 `http://127.0.0.1:8000`에서 열리고 `/docs`에 전체 목록이 있습니다.

| 요청 | 권한 | 내용 |
|---|---|---|
| `GET /health` · `/api/scenarios` · `/api/airspace/snapshot` | 없음 | 상태, 시나리오 목록, 현재 공역 |
| `POST /auth/token` | 없음 | 로그인 |
| `POST /api/scenarios/{이름}/run` | operator 이상 | 실행을 예약하고 `run_id` 반환 |
| `GET /api/runs/{run_id}` | 없음 | 실행 상태와 결과 |
| `POST /simulate` · `/scenarios/{이름}/run` | operator 이상 | 끝날 때까지 기다렸다가 결과 반환 |
| `WS /ws/telemetry` | 허용한 웹 주소 | 위치 입력과 실시간 공역 상태 |

```sh
TOKEN=$(curl -s http://127.0.0.1:8000/auth/token -H 'Content-Type: application/json' \
  -d '{"username": "operator", "password": "op123"}' | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -s http://127.0.0.1:8000/simulate -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"drones": 20, "duration": 60}'
```

위 비밀번호는 내 컴퓨터에서 시험할 때 쓰는 기본값입니다. 다른 기기에서 접속하게 하려면 `SDACS_PROD=1`과
`SDACS_JWT_SECRET`, `SDACS_ADMIN_PASSWORD`, `SDACS_OPERATOR_PASSWORD`, `SDACS_VIEWER_PASSWORD`를 설정하세요.
하나라도 빠지면 서버가 시작하지 않습니다. 대시보드에는 로그인이 없으므로 공개된 주소로 열지 마세요.

[Docker로 실행](../docker/README.md) · [React 관리 화면](../frontend/README.md)

## 문제 해결

| 증상 | 확인할 내용 |
|---|---|
| 3D 화면이 비어 있음 | HTML 파일을 직접 열지 말고 `python scripts/serve.py`로 여세요 |
| `ModuleNotFoundError` | 가상 환경을 활성화하고 `python -m pip install -e .`을 다시 실행하세요 |
| 포트가 사용 중 | `--port 8051`처럼 다른 번호를 지정하세요 |
| 한글이 깨짐 (Windows) | `$env:PYTHONUTF8 = "1"`을 설정한 뒤 실행하세요 |
| 느림 | `--drones`나 `--duration`을 줄이세요. 100대까지는 보통 실제 시간보다 빠릅니다 |
