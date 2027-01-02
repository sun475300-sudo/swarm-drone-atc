# SDACS 구조

Python 엔진과 브라우저 시뮬레이터는 서로 다른 프로그램입니다. 정량 결과는 모두 Python 엔진에서 나오고,
브라우저 화면은 시연과 교육에 씁니다.

```mermaid
flowchart TB
    subgraph UI["실행과 화면"]
        CLI["명령행 main.py"]
        DASH["3D 대시보드 visualization/"]
        API["FastAPI api/"]
        WS["WebSocket 브리지 simulation/ws_bridge.py"]
    end
    subgraph SIM["모의 비행 simulation/"]
        ENGINE["SwarmSimulator (SimPy)"]
        WIND["바람 weather.py"]
        STATS["집계 analytics.py"]
        SWEEP["시나리오·Monte Carlo"]
    end
    subgraph CTRL["관제 src/airspace_control/ — 1초마다"]
        CLEAR["이륙 허가와 경로 배정"]
        SCAN["충돌 예측과 회피 권고"]
        WATCH["침입·통신 두절 감시"]
    end
    AGENT["드론 simulation/drone_agent.py — 0.1초마다"]

    CLI --> ENGINE
    DASH --> ENGINE
    API --> ENGINE
    WS --> ENGINE
    SWEEP --> ENGINE
    ENGINE --> CTRL
    CTRL -- "허가·경로·권고" --> AGENT
    AGENT -- "위치·속도 (0.5초마다)" --> CTRL
    WIND --> AGENT
    ENGINE --> STATS
```

드론과 관제는 [통신 모듈](../src/airspace_control/comms/communication_bus.py)로만 정보를 주고받습니다.
평균 20 ms의 지연과 설정한 손실률이 적용되므로, 관제는 조금 지난 위치를 보고 판단합니다.

## 한 번의 비행

1. **요청** 지상의 드론이 목적지와 함께 이륙을 요청합니다.
2. **허가** 관제가 비행금지구역, 출발지와 목적지의 점유를 확인합니다. 통과하면 [A\*](../src/airspace_control/planning/flight_path_planner.py)로
   금지구역을 돌아가는 경로를 배정합니다. 3~6건이 한꺼번에 들어오면 [CBS](../simulation/cbs_planner/cbs.py)로 서로 겹치지 않는 경로를
   먼저 찾고, 제한 시간 안에 찾지 못하면 A\*를 씁니다.
3. **순항** 고도 60 m에서 배정받은 경유점을 따라갑니다. 정해진 시간 안에 허가를 받지 못한 요청은 무효입니다.
4. **회피** 아래 순서로 처리하고, 끝나면 원래 경로로 돌아갑니다.
5. **착륙** 배정받은 자리 80 m 앞부터 속도를 줄이고, 자리 위 3 m 이내에서 하강합니다. 자리는 다음 목적지를 정할 때 서 있는 기체와 먼저 배정받은 기체에서 50 m 이상 떨어진 곳으로 고릅니다. 착륙하면 충전하고 다음 목적지를 받습니다.

## 충돌 회피

[관제](../src/airspace_control/controller/airspace_controller.py)가 1초마다 모든 비행 기체의 쌍을 확인합니다.

1. 지금 속도를 유지할 때 가장 가까워지는 시각과 거리(CPA)를 계산합니다. 최소 30초, 천천히 가까워지는 쌍은 최대 90초 앞까지 봅니다.
2. 그 시점에 수평 50 m, 수직 15 m 기준을 함께 어기면 위험으로 기록하고, 급한 쌍부터 한 기체에 권고를 보냅니다.
   우선순위가 낮은 기체가 피하고, 같으면 번호가 큰 기체가 피합니다. 이착륙 중이거나 통신이 끊긴 기체에는 보내지 않습니다.
3. [권고](../src/airspace_control/avoidance/resolution_advisory.py)는 22.5 m 하강 또는 상승이 기본입니다. 그 고도에 다른 기체가 있으면 반대 고도를,
   둘 다 막혀 있으면 선회를 고릅니다. 같은 순간에 권고를 받은 기체끼리는 같은 고도를 고르지 않습니다.
   순항 고도로 돌아가다 그 고도의 기체와 만나게 되면 돌아가기를 멈추고 지금 고도에 머뭅니다. 고도를 바꿀 수 없는데 8초도 남지 않았거나 4초 안에 가까워지는 쌍은
   [APF](../simulation/apf_engine/apf.py) 척력으로 밀어냅니다.
4. 6초 뒤에도 위험이 남아 있으면 다시 권고합니다. 그 사이 다른 권고로 기동이 바뀌면 기다리지 않고 다시 확인합니다.

바람이 5 m/s를 넘거나 비행 기체가 50대를 넘으면 수평 기준을 최대 1.6배까지 넓힙니다.

## 비정상 상황

| 상황 | 처리 |
|---|---|
| 통신 두절 | 30초 제자리 대기 → 80 m로 상승해 가까운 착륙장으로 귀환 → 착륙. 관제는 10초 동안 소식이 없으면 두절로 기록 |
| 모터 고장 | 그 자리에서 하강. 주변 기체에는 정지 권고 |
| 배터리 5% 미만 | 그 자리에 착륙 |
| GPS 상실 | 5초 대기 후 그 자리에 착륙 |
| 비행금지구역 추가 | 지나갈 예정인 기체의 경로를 다시 배정. 목적지가 구역 안이면 귀환 |
| 미등록 기체 | 이륙 후 첫 위치를 받으면 침입으로 기록. 등록 기체가 피함 |

## 연결되지 않은 부분

- `*_gpu.py`와 `multi_gpu.py`는 [성능 비교](gpu_benchmark_report.md)용입니다. 모의 비행 엔진은 CPU(NumPy)로만 계산합니다.
- [Voronoi 분할](../simulation/voronoi_airspace/)은 10초마다 계산해 허가 판단에 참고하지만, 비행 중 고도 배정에는 쓰지 않습니다.
- [관제사 여러 명](../simulation/multi_controller.py), [위협 평가](../simulation/threat_assessment.py), [예약표](../simulation/airspace_reservation.py)는
  따로 쓰는 모듈이며 엔진이 부르지 않습니다.
- [실기체 연결](MAVLINK_SPEC.md)은 아직 비행으로 시험하지 않았습니다.

## 폴더

| 폴더 | 내용 |
|---|---|
| `src/airspace_control/` | 관제, 회피 권고, 경로 계획, 통신, 기체 상태 |
| `src/analytics/`, `benchmarks/` | 벤치마크 지표와 비교 방법(ORCA·VO·CBS·SDACS 엔진·SDACS 근사 모델) |
| `src/hardware/` | 비행 제어기 연결 |
| `simulation/` | 모의 비행 엔진, 알고리즘, 시나리오 실행 |
| `config/` | 기본 설정, 시나리오 10종, Monte Carlo 조건 |
| `visualization/`, `api/`, `frontend/` | 대시보드, 웹 API, React 관리 화면 |
| `docs/` | 공개 사이트와 브라우저 시뮬레이터, 문서 |
| `desktop/` | 브라우저 시뮬레이터를 담은 Electron 앱 |
