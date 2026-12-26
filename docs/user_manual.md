# SDACS 사용자 매뉴얼

설치, 명령, 설정을 정리합니다. 시스템이 어떻게 움직이는지는 [구조](architecture.md)를, 시험 결과는
[실행 점검 보고서](validation/run-report.md)를 참고하세요.

## 설치

Python 3.10 이상이 필요합니다. 그래픽카드는 없어도 됩니다.

```sh
git clone https://github.com/sun475300-sudo/swarm-drone-atc.git
cd swarm-drone-atc
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

| 추가 기능 | 설치 |
|---|---|
| 웹 API | `pip install -e ".[api]"` |
| 개발과 시험 | `pip install -e ".[dev]"` |
| 실기체 연결 | `pip install -e ".[hardware]"` |
| GPU 성능 비교 | `pip install -e ".[gpu]"` |

브라우저 시뮬레이터만 쓴다면 Python 패키지를 설치하지 않고 `python scripts/serve.py`를 실행해도 됩니다.
Windows에서는 [scripts/RUN_SIMULATOR.bat](../scripts/RUN_SIMULATOR.bat)을 더블클릭하세요.

## 명령

모든 명령은 저장소 루트에서 `python main.py <명령>`으로 실행합니다. 세부 옵션은 `--help`로 확인합니다.

| 명령 | 하는 일 | 주요 옵션 (기본값) |
|---|---|---|
| `simulate` | 한 번 모의 비행 | `--drones 100` `--duration 600` `--seed 42` `--output 파일.json` |
| `scenario` | 정해진 상황 실행 | `--list` · `<이름> --runs 1 --seed 42 --duration 초` |
| `monte-carlo` | 조건을 바꿔 가며 반복 | `--mode quick`(80회) · `full`(38,400회) |
| `visualize` | 3D 대시보드 | `--drones 30` `--host 127.0.0.1` `--port 8050` |
| `visualize-3d` | 브라우저 시뮬레이터 | 없음 |
| `benchmark` | 회피 방법 비교 | `--scenario 01_corridor_crossing` `--method orca\|vo\|cbs\|sdacs_hybrid` |
| `api` | 웹 API 서버 | `--host 127.0.0.1` `--port 8000` |

`monte-carlo --mode full`은 설계만 되어 있고 전체를 실행한 기록은 없습니다. 100대·600초 한 번에 약 40초가 걸리므로
먼저 `quick`으로 시간을 가늠하세요.

### 결과 읽기

| 항목 | 뜻 |
|---|---|
| `collision_count` | 두 기체가 5 m 안에 들어온 기록. 1초마다 확인하므로 한 사건이 여러 번 셀 수 있음 |
| `near_miss_count` | 5~10 m |
| `conflicts_total` | 관제가 예측한 위험과, 50 m·15 m 기준을 실제로 어긴 기록의 합 |
| `conflict_resolution_rate_pct` | `1 - 충돌 / (위험 + 충돌)`. 위험 기록이 많을수록 높게 나오므로 충돌 수와 함께 볼 것 |
| `route_efficiency_mean` | 완료한 구간의 실제 거리 ÷ 직선 거리. 1에 가까울수록 좋음 |
| `null` 또는 `N/A` | 측정할 자료가 없음. 0이나 합격이 아님 |

## 시나리오

`config/scenario_params/`의 YAML 파일입니다. 결과는 [실행 점검 보고서](validation/run-report.md)에 있습니다.

| 이름 | 기체 | 상황 |
|---|---:|---|
| `nominal_baseline` | 10 | 비교 기준이 되는 저밀도 운항 |
| `high_density` | 100 | 분당 20기씩 출발하는 고밀도 교통 |
| `mass_takeoff` | 100 | 5개 이착륙장에서 한꺼번에 출발 |
| `multi_city` | 240 | 세 도시 분량을 한 공역에서 운항, 바람 포함 |
| `route_conflict` | 48 | 정면·직각·합류·추월로 만나는 24쌍 |
| `swarm_autonomous_no_preplan` | 20 | 경로를 미리 짜지 않고 비행 중에 회피 |
| `weather_disturbance` | 100 | 평균 7.6 m/s, 최대 12.6 m/s 바람과 돌풍 |
| `emergency_failure` | 80 | 3~7분 사이에 약 5%가 고장 |
| `comms_loss` | 50 | 1~10기의 통신이 30~180초 끊김 |
| `adversarial_intrusion` | 50 | 5분 뒤 미등록 기체 3기가 허가 없이 이륙 |

새 시나리오는 파일을 복사해 고치면 `scenario --list`에 나타납니다. 지원하지 않는 항목을 적으면 실행하지 않고 이름을 알려 줍니다.
`success_criteria`에 적은 기준은 결과의 `acceptance`에 충족(`true`), 미달(`false`), 판정 불가(`null`)로 표시됩니다.

## 설정

[기본 설정](../config/default_simulation.yaml)에서 자주 바꾸는 항목입니다.

| 항목 | 기본값 | 설명 |
|---|---:|---|
| `airspace.bounds_km` | ±5 km | 공역 크기. 이착륙장 위치도 함께 줄어듦 |
| `separation_standards.lateral_min_m` | 50 | 수평 분리 기준 |
| `separation_standards.vertical_min_m` | 15 | 수직 분리 기준 |
| `separation_standards.conflict_lookahead_s` | 90 | 느리게 가까워지는 쌍을 미리 보는 최대 시간 |
| `drones.launch_spacing_m` | 75 | 이착륙장 안의 대기 간격 |
| `controller.clearance_timeout_s` | 300 | 허가 요청의 유효 시간 |
| `controller.plan_routes` | 켜짐 | 끄면 경로를 짜지 않고 목적지만 배정 |

## 대시보드와 웹 API

`visualize`는 명령행과 같은 엔진을 실시간으로 보여 줍니다. 시나리오를 고르고 **시작**을 누르면 그 조건이 적용됩니다.

`api`는 `http://127.0.0.1:8000`에서 열리고 `/docs`에 전체 목록이 있습니다.

| 요청 | 권한 | 내용 |
|---|---|---|
| `GET /health` · `/api/scenarios` · `/api/airspace/snapshot` | 없음 | 상태, 시나리오 목록, 현재 공역 |
| `POST /auth/token` | 없음 | 로그인 |
| `POST /api/scenarios/{이름}/run` | operator | 실행을 예약하고 `run_id` 반환 |
| `GET /api/runs/{run_id}` | 없음 | 실행 상태와 결과 |
| `POST /simulate` · `/scenarios/{이름}/run` | operator | 끝날 때까지 기다렸다가 결과 반환 |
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
| `ModuleNotFoundError` | 가상환경을 활성화하고 `pip install -e .`을 다시 실행하세요 |
| 포트가 사용 중 | `--port 8051`처럼 다른 번호를 지정하세요 |
| 한글이 깨짐 (Windows) | `$env:PYTHONUTF8 = "1"`을 설정한 뒤 실행하세요 |
| 느림 | `--drones`나 `--duration`을 줄이세요. 100대까지는 보통 실제 시간보다 빠릅니다 |
