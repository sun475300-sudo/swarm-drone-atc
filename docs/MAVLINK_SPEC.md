# 실기체 연결 규격 (MAVLink)

기체에 싣는 보조 컴퓨터가 비행 제어기(Pixhawk)와 지상 관제 사이에서 하는 일을 정리합니다.
구현은 [onboard_bridge.py](../src/hardware/onboard_bridge.py)이며, **실기체나 HITL에서 시험한 기록은 아직 없습니다.**
검증 절차는 [HITL 점검표](HITL_CHECKLIST.md)를 따릅니다.

```text
비행 제어기 ──MAVLink v2 (UART/UDP)── onboard_bridge ──JSON over WebSocket── 지상 관제
```

## 실행

```sh
pip install -e ".[hardware]"      # 직렬 포트를 쓰면 pyserial도 설치
python -m src.hardware.onboard_bridge --drone-id 7 \
    --mavlink-uri udp:0.0.0.0:14550 --ground-uri ws://127.0.0.1:5555
```

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--drone-id` | 필수 | 0 이상의 정수 |
| `--mavlink-uri` | 필수 | pymavlink 연결 문자열 |
| `--ground-uri` | 필수 | 지상 관제의 WebSocket 주소 |
| `--telemetry-hz` | 20 | 텔레메트리 확인 주기 |
| `--no-remote-id` | 꺼짐 | Remote ID 전달을 끔 |

연결이 끊기면 0.5·1·2·5·10초 간격으로 최대 10회 다시 시도하고, 모두 실패하면 종료합니다.

## 비행 제어기에서 읽는 메시지

| 메시지 | 쓰는 값 |
|---|---|
| `GLOBAL_POSITION_INT` | 위도·경도·고도(MSL·이륙 지점 기준), 속도(북·동·하), 방위. 이 메시지가 와야 한 프레임을 만든다 |
| `SYS_STATUS` | 배터리 잔량(%). 모르면 -1 |
| `HEARTBEAT` | 비행 모드, 시동 여부, 마지막 수신 시각 |
| `GPS_RAW_INT` | GPS 수신 상태 |
| `ATTITUDE` | 롤·피치·요. `hdg`가 없으면(65535) 요 값으로 방위를 대신한다 |

## 지상 관제로 보내는 JSON

```json
{
  "drone_id": 7, "t_ns": 1798000000000000000,
  "pos": {"lat": 35.1595, "lon": 126.8526, "alt": 90.0},
  "vel": {"x": 5.0, "y": -1.2, "z": 0.0},
  "head": 270.5, "bat": 82.0, "mode": "SAFETY_ARMED|custom=4", "armed": true, "fix": 3,
  "att": {"roll": 0.01, "pitch": -0.02, "yaw": 1.57, "t_ns": 1798000000000000000}
}
```

`pos.alt`은 평균 해수면 기준 고도, `vel.z`는 아래쪽이 양수입니다. `att`는 자세를 받은 뒤에만 들어갑니다.

> 이 저장소의 [FastAPI 서버](../api/fastapi_server.py)는 원점 기준 `x, y, z`(m)만 받습니다. 위도·경도를 그대로 보내면
> 거절하므로, 두 프로그램을 잇기 전에 기준점을 정해 좌표를 바꾸는 단계가 필요합니다.
> 변환식은 [geo_math.py](../src/airspace_control/utils/geo_math.py)의 `lla_to_ned`에 있습니다.

## 지상 관제에서 받는 명령

명령마다 비행 제어기의 `COMMAND_ACK`를 최대 3초 기다리고, 수락된 경우에만 성공으로 셉니다.

| 명령 | 예 | 보내는 MAVLink |
|---|---|---|
| 이륙 | `{"name": "TAKEOFF", "alt_m": 20}` | `COMMAND_LONG` · `MAV_CMD_NAV_TAKEOFF` |
| 착륙 | `{"name": "LAND"}` | `COMMAND_LONG` · `MAV_CMD_NAV_LAND` |
| 귀환 | `{"name": "RTL"}` | `COMMAND_LONG` · `MAV_CMD_NAV_RETURN_TO_LAUNCH` |
| 이동 | `{"name": "GOTO", "lat_deg": 35.16, "lon_deg": 126.85, "alt_m": 40}` | `COMMAND_INT` · `MAV_CMD_DO_REPOSITION`. 고도는 이륙 지점 기준 |
| 모드 변경 | `{"name": "SET_MODE", "custom_mode": 5}` | `COMMAND_LONG` · `MAV_CMD_DO_SET_MODE` |

## 구현 상태

| 기능 | 상태 |
|---|---|
| 텔레메트리 수집·전송, 명령 전달, 재연결 | 구현. 가짜 연결을 쓰는 단위 시험 통과 |
| `SET_POSITION_TARGET_LOCAL_NED`, `SET_MODE` 전송 함수 | 구현했지만 실행 루프에서 부르지 않음 |
| 통신 두절 3단계(대기 → 귀환 → 착륙) 상태 기계 | 구현했지만 실행 루프에 연결하지 않음. 지금은 비행 제어기의 자체 failsafe에 의존 |
| 시뮬레이터의 회피 권고(상승·하강·선회)를 기체 명령으로 변환 | 없음 |
| Remote ID | 전달 지점만 있음. 기본값은 로그 기록이며 실제 송신기는 `SDACS_REMOTE_ID_TRANSPORT`로 연결해야 함 |
