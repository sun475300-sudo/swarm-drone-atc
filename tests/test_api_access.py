"""웹 API의 접근 제어와 실행 요청 처리."""
from __future__ import annotations

import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from api import fastapi_server as backend
from api.auth import Role, create_token

RUN = {"seed": 1, "duration_s": 1}
HEAVY = [
    ("/api/scenarios/nominal_baseline/run", RUN),
    ("/scenarios/nominal_baseline/run", {"n_runs": 1, "duration": 1}),
    ("/simulate", {"drones": 2, "duration": 1}),
]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(backend, "STATE", backend.AppState())
    with TestClient(backend.app) as c:
        yield c


def _as(role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_token('tester', role)}"}


@pytest.mark.parametrize(("path", "body"), HEAVY)
def test_starting_a_simulation_needs_an_operator(client, path, body) -> None:
    assert client.post(path, json=body).status_code == 401
    assert client.post(path, json=body, headers={"Authorization": "Bearer anything"}).status_code == 401
    assert client.post(path, json=body, headers=_as(Role.VIEWER)).status_code == 403
    assert client.post(path, json=body, headers=_as(Role.OPERATOR)).status_code == 200


def test_a_started_run_finishes_and_reports_metrics(client) -> None:
    run_id = client.post(HEAVY[0][0], json=RUN, headers=_as(Role.OPERATOR)).json()["data"]["run_id"]
    for _ in range(100):
        data = client.get(f"/api/runs/{run_id}").json()["data"]
        if data["status"] in ("completed", "failed"):
            break
        time.sleep(0.1)
    assert data["status"] == "completed"
    assert data["metrics"]["n_drones"] == 10


def test_unknown_scenario_is_rejected(client) -> None:
    assert client.post("/api/scenarios/no_such/run", json=RUN, headers=_as(Role.OPERATOR)).status_code == 404


def test_internal_errors_are_not_shown_to_the_caller(client, monkeypatch) -> None:
    def broken(**_kwargs):
        raise RuntimeError("/srv/secret/path is missing")

    monkeypatch.setattr(backend, "_run_simulation_sync", broken)
    reply = client.post("/simulate", json={"drones": 2, "duration": 1}, headers=_as(Role.OPERATOR))
    assert reply.status_code == 500
    assert "secret" not in reply.text


def test_other_web_pages_cannot_feed_positions(client) -> None:
    from starlette.websockets import WebSocketDisconnect

    for own_page in ("http://localhost:5173", "http://testserver"):
        with client.websocket_connect("/ws/telemetry", headers={"origin": own_page}):
            pass
    with pytest.raises(WebSocketDisconnect), client.websocket_connect(
        "/ws/telemetry", headers={"origin": "https://example.org"}
    ) as ws:
        ws.receive_text()


def test_silent_aircraft_leave_the_live_view(monkeypatch) -> None:
    state = backend.AppState()
    clock = [100.0]
    monkeypatch.setattr(backend.time, "monotonic", lambda: clock[0])
    backend._process_live_telemetry(state, {"id": "A", "pos": [0, 0, 60]})
    clock[0] += backend.TRACK_TTL_S + 1
    update = backend._process_live_telemetry(state, {"id": "B", "pos": [500, 0, 60]})
    assert [d["id"] for d in update["drones"]] == ["B"]
    assert set(state.live_corridors) == {"B"}


def test_number_of_live_aircraft_is_limited(monkeypatch) -> None:
    monkeypatch.setattr(backend, "MAX_LIVE_TRACKS", 2)
    state = backend.AppState()
    for drone_id in ("A", "B"):
        backend._process_live_telemetry(state, {"id": drone_id, "pos": [0, 0, 60]})
    with pytest.raises(ValueError, match="too many"):
        backend._process_live_telemetry(state, {"id": "C", "pos": [0, 0, 60]})
    backend._process_live_telemetry(state, {"id": "A", "pos": [10, 0, 60]})
