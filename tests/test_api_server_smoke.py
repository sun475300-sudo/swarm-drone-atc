"""웹 API: 실시간 위치 입력 처리와 서버 기본 설정."""

from __future__ import annotations

import asyncio
import importlib
import json
import sys
import types

import pytest

pytest.importorskip("fastapi")


def test_fastapi_backend_module_imports_when_dependency_available():
    mod = importlib.import_module("api.fastapi_server")
    assert mod is not None


def test_run_dev_server_defaults_to_loopback(monkeypatch: pytest.MonkeyPatch):
    backend = importlib.import_module("api.fastapi_server")
    captured: dict[str, object] = {}

    def fake_run(app, host: str, port: int, log_level: str) -> None:
        captured["app"] = app
        captured["host"] = host
        captured["port"] = port
        captured["log_level"] = log_level

    monkeypatch.setitem(sys.modules, "uvicorn", types.SimpleNamespace(run=fake_run))

    backend.run_dev_server()

    assert captured == {
        "app": backend.app,
        "host": "127.0.0.1",
        "port": 8000,
        "log_level": "info",
    }


def test_process_live_telemetry_generates_conflict_and_advisory(monkeypatch: pytest.MonkeyPatch):
    backend = importlib.import_module("api.fastapi_server")
    monkeypatch.setattr(backend, "_build_scenario_catalog", lambda: {})

    state = backend.AppState()
    first = backend._process_live_telemetry(
        state,
        {
            "type": "telemetry",
            "drone_id": "drone-a",
            "position": [0.0, 0.0, 120.0],
            "velocity": [4.0, 0.0, 0.0],
            "battery_pct": 95.0,
            "timestamp_ns": 1_000_000_000,
        },
    )
    second = backend._process_live_telemetry(
        state,
        {
            "type": "telemetry",
            "drone_id": "drone-b",
            "position": [5.0, 0.0, 121.0],
            "velocity": [-4.0, 0.0, 0.0],
            "battery_pct": 91.0,
            "timestamp_ns": 1_100_000_000,
        },
    )

    assert first["type"] == "live_airspace_update"
    assert len(second["drones"]) == 2
    assert len(second["conflicts"]) >= 1
    assert len(second["advisories"]) >= 1
    assert second["advisories"][0]["target_drone_id"] == "drone-b"
    assert second["stats"]["active_corridors"] >= 2
    assert state.snapshot.conflicts


def test_process_live_telemetry_replaces_previous_corridor_for_same_drone(monkeypatch: pytest.MonkeyPatch):
    backend = importlib.import_module("api.fastapi_server")
    monkeypatch.setattr(backend, "_build_scenario_catalog", lambda: {})

    state = backend.AppState()
    backend._process_live_telemetry(
        state,
        {
            "drone_id": "drone-a",
            "position": [0.0, 0.0, 100.0],
            "velocity": [1.0, 0.0, 0.0],
            "timestamp_ns": 1_000_000_000,
        },
    )
    first_corridor_id = state.live_corridors["drone-a"]

    result = backend._process_live_telemetry(
        state,
        {
            "drone_id": "drone-a",
            "position": [50.0, 0.0, 100.0],
            "velocity": [1.0, 0.0, 0.0],
            "timestamp_ns": 2_000_000_000,
        },
    )

    second_corridor_id = state.live_corridors["drone-a"]
    assert second_corridor_id != first_corridor_id
    assert result["stats"]["total_corridors"] == 1
    assert first_corridor_id not in state.live_grid.corridors


@pytest.mark.asyncio
async def test_ws_telemetry_broadcasts_live_airspace_update(monkeypatch: pytest.MonkeyPatch):
    backend = importlib.import_module("api.fastapi_server")

    state = backend.AppState()
    monkeypatch.setattr(backend, "STATE", state)

    class FakeWebSocket:
        headers: dict[str, str] = {}

        def __init__(self, incoming: list[str]) -> None:
            self._incoming = iter(incoming)
            self.outgoing: list[dict] = []
            self.accepted = False

        async def accept(self) -> None:
            self.accepted = True

        async def receive_text(self) -> str:
            try:
                return next(self._incoming)
            except StopIteration as exc:
                raise backend.WebSocketDisconnect() from exc

        async def send_text(self, text: str) -> None:
            self.outgoing.append(json.loads(text))

    ws = FakeWebSocket(
        [
            json.dumps([]),
            json.dumps({"id": "no-location"}),
            json.dumps({"id": "wrong-shape", "pos": {"lat": 0, "lon": 1, "alt": 2}}),
            json.dumps(
                {
                    "type": "telemetry",
                    "drone_id": "drone-a",
                    "position": [0.0, 0.0, 120.0],
                    "velocity": [4.0, 0.0, 0.0],
                    "timestamp_ns": 1_000_000_000,
                }
            ),
            json.dumps(
                {
                    "type": "telemetry",
                    "drone_id": "drone-b",
                    "position": [5.0, 0.0, 121.0],
                    "velocity": [-4.0, 0.0, 0.0],
                    "timestamp_ns": 1_100_000_000,
                }
            ),
        ]
    )

    await backend.ws_telemetry(ws)
    assert all(message["type"] == "error" for message in ws.outgoing[:3])
    first, second = ws.outgoing[3:]
    assert first["source"] == second["source"] == "submitted"

    assert first["type"] == "live_airspace_update"
    assert len(first["drones"]) == 1
    assert second["type"] == "live_airspace_update"
    assert len(second["drones"]) == 2
    assert second["conflicts"]
    assert second["advisories"]


@pytest.mark.parametrize("extra", [
    {"pos": [0, 1]}, {"position": None}, {"pos": {"x": 1}}, {"pos": [0, 1, True]},
    {"position": [None, 1, 2]}, {"velocity": [1, 2, float("inf")]}, {"vel": {"x": 0}},
    {"heading": float("nan")}, {"battery_pct": 101}, {"timestamp_ns": -1}, {"t": None},
])
def test_bad_telemetry_cannot_change_the_view(extra):
    backend = importlib.import_module("api.fastapi_server")
    state = backend.AppState()
    before = state.snapshot
    with pytest.raises(ValueError):
        backend._process_live_telemetry(state, {"id": "A", "pos": [1, 2, 3], **extra})
    assert state.snapshot is before and not state.live_tracks


@pytest.mark.asyncio
async def test_demo_stops_after_the_first_valid_submission(monkeypatch):
    backend = importlib.import_module("api.fastapi_server")
    state = backend.AppState()
    monkeypatch.setattr(backend, "STATE", state)
    assert (await backend.get_snapshot())["data"]["source"] == "waiting"
    started = asyncio.Event()

    async def capture(packet):
        assert packet["source"] == "demo"
        started.set()

    monkeypatch.setattr(state, "broadcast", capture)
    task = asyncio.create_task(backend._demo_telemetry_stream())
    await asyncio.wait_for(started.wait(), timeout=3)
    assert (await backend.get_snapshot())["data"]["source"] == "demo"
    backend._process_live_telemetry(state, {"id": "A", "pos": [0, 1, 2], "vel": {"x": 0, "y": 0, "z": 0}})
    await asyncio.wait_for(task, timeout=3)
    state.snapshot.received_at -= 6.0
    data = (await backend.get_snapshot())["data"]
    assert data["age_ms"] >= 6000 and data["source"] == "submitted"
    assert [row["id"] for row in data["drones"]] == ["A"]
