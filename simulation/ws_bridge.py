"""
WebSocket 브리지 — Python 모의 비행 상태를 3D 화면으로 단방향 전송

asyncio WebSocket 서버 (port 8765)로 시뮬레이션 스냅샷을 스트리밍.
swarm_3d_simulator.html?live=1 에서 ws://127.0.0.1:8765 로 연결한다.
위치와 속도의 성분 순서는 [동, 북, 고도]이며 t는 시뮬레이션 시간(초)이다.

실행: python simulation/ws_bridge.py [--drones 50] [--port 8765]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def _build_snapshot(sim, backend: dict) -> dict:
    """Return the same packet used by the live bridge and schema tests."""
    # 이벤트는 analytics가 집계하고 CBS 시도·성공 횟수만 컨트롤러가 관리한다.
    ctrl = sim.controller
    snapshot = {
        "t": round(float(sim.env.now), 1),
        "drones": [],
        "stats": {
            **sim.analytics.live_counts(),
            "cbs_attempts": ctrl._cbs_attempts,
            "cbs_successes": ctrl._cbs_successes,
        },
        "backend": backend.get("device", "cpu"),
    }

    # SwarmSimulator._drones[id] = DroneState (직접 속성, state 래퍼 없음)
    for did, drone in sim._drones.items():
        snapshot["drones"].append({
            "id": did,
            "pos": [round(float(x), 1) for x in drone.position],
            "vel": [round(float(x), 1) for x in drone.velocity],
            "phase": drone.flight_phase.name,
            "battery": round(float(drone.battery_pct), 1),
        })
    return snapshot


async def _run_simulation(drones: int, seed: int, port: int, host: str = "127.0.0.1"):
    """시뮬레이션을 실행하면서 WebSocket으로 스냅샷 스트리밍."""
    try:
        import websockets
    except ImportError:
        print("websockets 패키지가 필요합니다: pip install websockets")
        return

    from simulation.apf_engine import get_apf_backend_info
    from simulation.simulator import SwarmSimulator

    backend = get_apf_backend_info()
    gpu_name = backend.get("gpu", "CPU") or "CPU"
    print(
        f"[SDACS] WebSocket 브릿지 시작: {drones}기, host={host} port={port} [{gpu_name}]",
        flush=True,
    )

    clients: set = set()

    async def handler(websocket):
        clients.add(websocket)
        try:
            await websocket.wait_closed()
        finally:
            clients.discard(websocket)

    # 보안: 기본은 loopback 만(127.0.0.1). 외부 노출은 명시적 --host 0.0.0.0 또는
    # SDACS_WS_HOST 환경변수로 옵트인. 인증 없는 텔레메트리 스트림이 같은 LAN 의
    # 임의 클라이언트에게 노출되는 것을 차단.
    await websockets.serve(handler, host, port)
    if host in ("0.0.0.0", "::"):
        print(
            f"[WARNING] ws://{host}:{port} 모든 인터페이스 노출: LAN 내 임의 청취 가능",
            flush=True,
        )
    print(f"[READY] ws://{host}:{port} 대기 중", flush=True)

    cfg = {"drones": {"default_count": drones}}
    sim = SwarmSimulator(seed=seed, scenario_cfg=cfg)

    # SwarmSimulator.run()이 일괄 실행 패턴이라, 라이브 스트리밍을 위해
    # 드론 스폰 + 컨트롤러/APF 루프를 명시적으로 시작해 incremental tick.
    sim._spawn_drones()
    sim.env.process(sim.controller.run())
    sim.env.process(sim._apf_batch_loop())

    # SimPy 환경을 0.1초씩 진행하면서 스냅샷 전송
    dt = 0.1
    tick = 0
    while True:
        sim.env.run(until=sim.env.now + dt)
        tick += 1

        # 모의 시간 0.5초마다 전송한다. 실제 수신 간격은 실행 속도에 따라 달라진다.
        if tick % 5 != 0:
            await asyncio.sleep(0.01)
            continue

        # Keep the simulation advancing, but skip the per-drone copy when nobody is listening.
        if clients:
            try:
                msg = json.dumps(_build_snapshot(sim, backend), ensure_ascii=False, allow_nan=False)
            except ValueError as exc:
                # An invalid tick must not close the bridge or refresh the browser's last good frame.
                print(f"[SDACS] Skipping invalid snapshot: {exc}", file=sys.stderr)
            else:
                await asyncio.gather(
                    *[c.send(msg) for c in clients],
                    return_exceptions=True,
                )

        await asyncio.sleep(0.05)


def main():
    """``main`` 동작을 수행한다."""
    parser = argparse.ArgumentParser(description="WebSocket 시뮬레이션 브릿지")
    parser.add_argument("--drones", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--port", type=int, default=8765)
    # 보안: 기본 loopback. SDACS_WS_HOST 환경변수로도 옵트인 가능.
    parser.add_argument(
        "--host",
        type=str,
        default=os.environ.get("SDACS_WS_HOST", "127.0.0.1"),
        help="바인딩 호스트 (기본 127.0.0.1 loopback; 외부 노출은 0.0.0.0 명시)",
    )
    args = parser.parse_args()

    asyncio.run(_run_simulation(args.drones, args.seed, args.port, args.host))


if __name__ == "__main__":
    main()
