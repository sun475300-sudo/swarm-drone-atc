"""ODYSSEY Phase 466 — Telemetry JSON Schema 적합성.

ws_bridge.py 가 외부로 송신하는 모의 시간 0.5초 간격의 스냅샷이 표준 스키마와 호환되는지 확인.
스키마 자체 + 표준 예제 페이로드를 jsonschema(또는 수동 검증) 양쪽으로 검증.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from simulation.analytics import SimulationAnalytics
from simulation.ws_bridge import _build_snapshot

SCHEMA = Path(__file__).resolve().parents[1] / "docs" / "schemas" / "telemetry.schema.json"

EXAMPLE = {
    "t": 12.5,
    "drones": [
        {
            "id": "DR001",
            "pos": [10.0, 0.5, -3.2],
            "vel": [1.1, 0.0, 0.0],
            "phase": "CRUISE",
            "battery": 87.4,
        }
    ],
    "stats": {
        "collisions": 0, "near_misses": 1, "conflicts": 3,
        "advisories": 2, "cbs_attempts": 5, "cbs_successes": 5,
    },
    "backend": "cpu",
}


def test_schema_file_loads_as_draft7():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema.get("$schema", "").endswith("draft-07/schema#")
    assert schema["required"] == ["t", "drones", "stats", "backend"]
    drone = schema["properties"]["drones"]["items"]
    assert drone["properties"]["pos"]["minItems"] == 3
    assert drone["properties"]["battery"]["maximum"] == 100


def test_example_payload_matches_schema_shape():
    """jsonschema 미설치 환경에서도 동작하는 핵심 형상 검증."""
    payload = EXAMPLE
    assert {"t", "drones", "stats", "backend"} <= payload.keys()
    assert isinstance(payload["t"], (int, float)) and payload["t"] >= 0
    for d in payload["drones"]:
        assert {"id", "pos", "vel", "phase", "battery"} <= d.keys()
        assert len(d["pos"]) == 3 and len(d["vel"]) == 3
        assert 0 <= d["battery"] <= 100
    s = payload["stats"]
    assert {"collisions", "near_misses", "conflicts", "advisories"} <= s.keys()
    assert all(s[k] >= 0 for k in s)


def test_ws_bridge_snapshot_matches_schema_keys():
    """Validate the packet sent over the wire, including data from the event counters."""
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    entity = EXAMPLE["drones"][0]
    drone = SimpleNamespace(
        position=entity["pos"], velocity=entity["vel"],
        flight_phase=SimpleNamespace(name=entity["phase"]), battery_pct=entity["battery"],
    )
    analytics = SimulationAnalytics({})
    for event in ["NEAR_MISS"] + ["CONFLICT"] * 3 + ["ADVISORY_ISSUED"] * 2:
        analytics.record_event(event, 0.1)
    sim = SimpleNamespace(
        env=SimpleNamespace(now=EXAMPLE["t"]), _drones={entity["id"]: drone},
        analytics=analytics, controller=SimpleNamespace(_cbs_attempts=5, _cbs_successes=5),
    )
    packet = json.loads(json.dumps(_build_snapshot(sim, {"device": "cpu"}), allow_nan=False))
    assert set(schema["required"]) <= packet.keys()
    assert set(schema["properties"]["stats"]["required"]) <= packet["stats"].keys()
    required = schema["properties"]["drones"]["items"]["required"]
    assert set(required) <= packet["drones"][0].keys()
    assert packet == EXAMPLE
