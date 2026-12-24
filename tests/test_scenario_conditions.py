"""시나리오 파일에 적은 조건이 실제 모의 비행에 적용되는지 확인한다."""
from __future__ import annotations

from collections import Counter

import numpy as np
import pytest

from simulation.scenario_runner import (
    _load_scenario,
    _translate_scenario,
    list_scenarios,
    run_scenario,
    scenario_config,
)
from simulation.simulator import SwarmSimulator
from src.airspace_control.agents.drone_state import CommsStatus, FlightPhase


def _events(sim: SwarmSimulator, kind: str) -> list[dict]:
    return [e for e in sim.analytics.events if e["type"] == kind]


def _start(cfg: dict, seed: int = 1) -> SwarmSimulator:
    sim = SwarmSimulator(scenario_cfg=cfg, seed=seed)
    sim.start()
    return sim


# ── 설정 파일 ─────────────────────────────────────────────────

@pytest.mark.parametrize("name", list_scenarios())
def test_every_setting_in_a_scenario_file_is_understood(name: str) -> None:
    raw = _load_scenario(name)
    assert _translate_scenario(raw)["drones"]["default_count"] == raw["drone_count"]


@pytest.mark.parametrize("raw", [
    {"drone_count": 5, "formation": {"pattern": "DIAMOND"}},
    {"drone_count": 5, "intrusion": {"count": 1, "behavior": {"LOITER": 1.0}}},
    {"drone_count": 5, "weather": {"wind_models": [{"type": "variable", "base_speed_ms": 5.0}]}},
    {"drone_count": 5, "weather": {"wind_models": [{"type": "tornado"}]}},
])
def test_settings_that_would_do_nothing_are_rejected(raw: dict) -> None:
    with pytest.raises(ValueError):
        SwarmSimulator(scenario_cfg=_translate_scenario(raw))


# ── 교통량과 공역 ─────────────────────────────────────────────

def test_area_and_traffic_mix_are_applied() -> None:
    cfg = _translate_scenario({
        "drone_count": 40, "area_km2": 25, "drone_profile_distribution": {"SURVEILLANCE": 0.5, "EMERGENCY": 0.5},
    })
    sim = _start(cfg)
    assert sim.bounds_m == pytest.approx(2500.0)
    assert {d.profile_name for d in sim._drones.values()} == {"SURVEILLANCE", "EMERGENCY"}


def test_arrival_rate_spreads_the_first_departures() -> None:
    def requested_in_first_minute(**extra) -> int:
        sim = _start(_translate_scenario({"drone_count": 60, **extra}))
        sim.env.run(until=60)
        return sum(e["type"] in ("CLEARANCE_APPROVED", "CLEARANCE_DENIED") for e in sim.analytics.events)

    assert requested_in_first_minute() >= 55
    assert 5 <= requested_in_first_minute(arrival_rate_per_min=20) <= 35


# ── 침입 ──────────────────────────────────────────────────────

def test_intruders_take_off_on_time_without_clearance_and_are_detected() -> None:
    sim = _start(_translate_scenario({"drone_count": 6, "intrusion": {"count": 2, "start_time_min": 1.0}}))
    sim.env.run(until=59)
    rogues = [d for d in sim._drones.values() if d.profile_name == "ROGUE"]
    assert len(rogues) == 2 and all(d.flight_phase == FlightPhase.GROUNDED for d in rogues)
    assert not _events(sim, "INTRUSION_DETECTED")

    sim.env.run(until=70)
    ids = {d.drone_id for d in rogues}
    assert all(d.is_active for d in rogues)
    assert not ids & {e["drone_id"] for e in _events(sim, "CLEARANCE_APPROVED")}
    assert {e["intruder_id"] for e in _events(sim, "INTRUSION_DETECTED")} == ids

    result = sim.analytics.finalize()
    assert result.intrusions == result.intrusions_detected == 2
    assert 0 < result.intrusion_detection_p90_s < 5


# ── 고장과 통신 두절 ──────────────────────────────────────────

def test_failures_follow_the_configured_window_and_types() -> None:
    raw = {
        "drone_count": 60,
        "failure_injection": {
            "start_time_min": 1.0, "end_time_min": 2.0, "failure_rate_pct": 60.0,
            "failure_types": {"GPS_LOSS": 0.5, "COMMS_LOSS": 0.5},
        },
    }
    sim = _start(_translate_scenario(raw))
    sim.env.run(until=180)
    failures = _events(sim, "FAILURE_INJECTED")
    assert {e["failure_type"] for e in failures} == {"GPS_LOSS", "COMMS_LOSS"}
    assert all(60 <= e["t"] <= 120 for e in failures)
    assert 0.3 * 60 <= len(failures) <= 0.8 * 60


def test_comms_outages_start_and_end_as_configured() -> None:
    raw = {
        "drone_count": 10,
        "comms_loss": {
            "trigger_time_range": [30, 40], "affected_drone_count_range": [3, 3], "duration_range_s": [10, 15],
        },
    }
    sim = _start(_translate_scenario(raw))
    sim.env.run(until=41)
    lost = [d.drone_id for d in sim._drones.values() if d.comms_status == CommsStatus.LOST]
    assert len(lost) == 3
    assert all(30 <= e["t"] <= 40 for e in _events(sim, "COMMS_LOSS_INJECTED"))
    sim.env.run(until=60)
    assert all(d.comms_status == CommsStatus.NOMINAL for d in sim._drones.values())


# ── 조우와 경로 계획 ──────────────────────────────────────────

def test_encounter_pairs_would_meet_without_avoidance() -> None:
    cfg = scenario_config("route_conflict")
    sim = _start(cfg)
    drones = list(sim._drones.values())
    meeting_s = cfg["encounters"]["time_to_meeting_s"]
    for a, b in zip(drones[::2], drones[1::2], strict=True):
        gap = (a.position + a.velocity * meeting_s) - (b.position + b.velocity * meeting_s)
        assert np.linalg.norm(gap) < 15.0
        assert np.linalg.norm(a.position - b.position) > 150.0
        assert not any(sim.planner.in_no_fly_zone(d.position) for d in (a, b))
    kinds = Counter(cfg["encounters"]["geometries"])
    assert set(kinds) == {"head_on", "crossing", "overtake", "converging"}


def test_flying_without_planned_routes_still_reaches_the_goal_and_avoids_the_zone() -> None:
    sim = _start({"drones": {"default_count": 8}, "controller": {"plan_routes": False}}, seed=3)
    zone, radius = sim.NFZ[0]["center"][:2], sim.NFZ[0]["radius_m"]
    outside = set()
    for t in range(1, 901):
        sim.env.run(until=t)
        for d in sim._drones.values():
            inside = np.linalg.norm(d.position[:2] - zone) < radius
            if not inside:
                outside.add(d.drone_id)
            assert not (inside and d.drone_id in outside and d.is_active)
    result = sim.analytics.finalize()
    assert result.completed_legs >= 6
    assert sim.controller._astar_count == sim.controller._cbs_attempts == 0


# ── 합격 기준 ─────────────────────────────────────────────────

def test_success_criteria_are_checked_against_the_result() -> None:
    row, = run_scenario("nominal_baseline", verbose=False, duration_override_s=5)
    assert row["acceptance"]["no_collision"] is True
    assert row["acceptance"]["route_efficiency"] is None  # 5초 안에는 완료 구간이 없어 판정할 수 없다
