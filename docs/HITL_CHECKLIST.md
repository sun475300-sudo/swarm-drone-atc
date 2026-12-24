# HITL 점검표

[실기체 연결 규격](MAVLINK_SPEC.md)에 적힌 기능을 ArduCopter SITL에서 먼저 확인하고, 같은 순서를 HITL에서 반복합니다.
**아직 이 점검표를 끝까지 통과한 기록이 없습니다.** 모든 시험은 프로펠러를 뗀 상태에서 시작하고, 시험 책임자가
조종기로 언제든 개입할 수 있어야 합니다.

## 1. 준비

- [ ] ArduCopter SITL(`sim_vehicle.py`)과 MAVProxy 설치
- [ ] `pip install -e ".[hardware]"`
- [ ] 지상 관제 역할을 할 WebSocket 서버 준비. 아래 코드는 받은 텔레메트리를 출력하고 입력한 명령을 보냅니다.

```python
# ground_stub.py — python ground_stub.py
import asyncio, websockets

async def handler(ws):
    async def show():
        async for message in ws:
            print(message)
    async def send():
        while True:
            await ws.send(await asyncio.to_thread(input))
    await asyncio.gather(show(), send())

async def main():
    async with websockets.serve(handler, "127.0.0.1", 5555):
        await asyncio.Future()

asyncio.run(main())
```

```sh
sim_vehicle.py -v ArduCopter --out=udp:127.0.0.1:14550 --console     # 터미널 1
python ground_stub.py                                                # 터미널 2
python -m src.hardware.onboard_bridge --drone-id 0 \
    --mavlink-uri udp:127.0.0.1:14550 --ground-uri ws://127.0.0.1:5555 --log-level DEBUG   # 터미널 3
```

## 2. 텔레메트리

| 확인 | 기대값 | 결과 |
|---|---|---|
| 브리지 로그 | `heartbeat received from system 1` | ☐ |
| 위치·고도 | MAVProxy 콘솔 값과 1 m 이내 | ☐ |
| 배터리 | MAVProxy의 잔량과 같음 | ☐ |
| 방위 | 기체를 돌렸을 때 0~360° 안에서 따라감 | ☐ |

## 3. 명령

터미널 2에 한 줄씩 입력합니다.

| 입력 | 기대값 | 결과 |
|---|---|---|
| `{"name": "SET_MODE", "custom_mode": 4}` | 모드가 GUIDED로 바뀜 | ☐ |
| `{"name": "TAKEOFF", "alt_m": 20}` | 시동 후 20 m까지 상승 | ☐ |
| `{"name": "GOTO", "lat_deg": …, "lon_deg": …, "alt_m": 20}` | 지정한 위치로 이동, 오차 2 m 이내 | ☐ |
| `{"name": "RTL"}` | 이륙 지점으로 귀환 | ☐ |
| `{"name": "LAND"}` | 그 자리에 착륙 후 시동 꺼짐 | ☐ |
| `{"name": "UNKNOWN"}` | 브리지가 거절하고 기체는 변화 없음 | ☐ |

## 4. 연결 장애

| 상황 | 기대값 | 결과 |
|---|---|---|
| 지상 서버를 껐다가 1분 안에 다시 켬 | 0.5·1·2·5·10초 간격으로 재시도 후 텔레메트리 재개 | ☐ |
| SITL을 껐다가 다시 켬 | 같은 방식으로 재연결 | ☐ |
| 10회 모두 실패 | 브리지 종료. 비행 제어기의 failsafe가 기체를 귀환시킴 | ☐ |

브리지가 스스로 대기·귀환·착륙을 지시하는 기능은 실행 루프에 연결돼 있지 않습니다. 현장 시험 전에
비행 제어기의 GCS·배터리·GPS failsafe 설정을 반드시 확인하세요.

## 5. 다음 단계로 넘어가는 기준

2~4절을 SITL에서 연속 3회, HITL에서 연속 3회 통과한 뒤에만 [현장 실증 절차](validation/field-trial.md)를 검토합니다.
