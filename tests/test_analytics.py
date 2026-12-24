"""
SimulationAnalytics / SimulationResult 단위 테스트
"""
from __future__ import annotations

import numpy as np
import pytest

from simulation.analytics import SimulationAnalytics, SimulationResult

pytestmark = pytest.mark.integration


@pytest.fixture
def analytics():
    cfg = {"logging": {"save_trajectory": True}}
    return SimulationAnalytics(cfg)


class TestSimulationResult:
    def test_to_dict_excludes_config_params(self):
        r = SimulationResult(seed=1, scenario="test", config_params={"a": 1})
        d = r.to_dict()
        assert "config_params" not in d
        assert d["seed"] == 1

    def test_check_acceptance_no_collision(self):
        r = SimulationResult(collision_count=0, conflict_resolution_rate_pct=99.9,
                             conflicts_total=10, completed_legs=4, route_efficiency_mean=1.05)
        checks = r.check_acceptance({
            "conflict_resolution_rate_pct": 99.5,
            "route_efficiency_max": 1.15,
        })
        assert checks["no_collision"] is True
        assert checks["conflict_res_rate"] is True
        assert checks["route_efficiency"] is True

    def test_check_acceptance_collision_fail(self):
        r = SimulationResult(collision_count=1)
        checks = r.check_acceptance({})
        assert checks["no_collision"] is False

    def test_check_acceptance_efficiency_fail(self):
        r = SimulationResult(collision_count=0, completed_legs=2, route_efficiency_mean=1.20)
        checks = r.check_acceptance({"route_efficiency_max": 1.15})
        assert checks["route_efficiency"] is False


class TestSimulationAnalytics:
    def test_record_collision(self, analytics):
        analytics.record_event("COLLISION", 5.0, drone_a="A", drone_b="B")
        result = analytics.finalize(seed=0, scenario="test", duration_s=10.0, n_drones=2)
        assert result.collision_count == 1

    def test_record_near_miss(self, analytics):
        analytics.record_event("NEAR_MISS", 3.0)
        result = analytics.finalize()
        assert result.near_miss_count == 1

    def test_record_conflict_and_advisory(self, analytics):
        analytics.record_event("CONFLICT", 1.0)
        analytics.record_event("ADVISORY_ISSUED", 1.0)
        result = analytics.finalize()
        assert result.conflicts_total == 1
        assert result.advisories_issued == 1

    def test_clearance_counts(self, analytics):
        analytics.record_event("CLEARANCE_APPROVED", 1.0)
        analytics.record_event("CLEARANCE_APPROVED", 2.0)
        analytics.record_event("CLEARANCE_DENIED", 3.0)
        result = analytics.finalize()
        assert result.clearances_approved == 2
        assert result.clearances_denied == 1

    def test_advisory_latency_percentiles(self, analytics):
        for lat in [0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0, 8.0, 9.0, 10.0]:
            analytics.record_advisory_latency(lat)
        result = analytics.finalize()
        assert result.advisory_latency_p50 > 0.0
        assert result.advisory_latency_p99 >= result.advisory_latency_p50

    def test_route_efficiency_calculation(self, analytics):
        # 완료된 구간만 집계: actual=1100, planned=1000 → 효율 1.1
        analytics.record_completed_leg("D1", 1100.0, 1000.0)
        analytics._flight_time["D1"] = 120.0
        result = analytics.finalize(n_drones=1)
        assert result.route_efficiency_mean == pytest.approx(1.1, rel=1e-3)
        assert result.completed_legs == 1

    def test_route_efficiency_no_completed_legs(self, analytics):
        # 완료 구간이 없으면 측정 불가 → 중립값 1.0, completed_legs=0
        analytics.record_planned_distance("D1", 1000.0)
        analytics._dist_actual["D1"] = 100.0  # 진행 중(부분 비행)
        result = analytics.finalize(n_drones=1)
        assert result.completed_legs == 0
        assert result.route_efficiency_mean == 1.0

    def test_conflict_resolution_rate_no_collision(self, analytics):
        analytics.record_event("CONFLICT", 1.0)
        analytics.record_event("CONFLICT", 2.0)
        # 충돌 없음
        result = analytics.finalize()
        assert result.conflict_resolution_rate_pct == pytest.approx(100.0)

    def test_conflict_resolution_rate_with_collision(self, analytics):
        analytics.record_event("CONFLICT", 1.0)
        analytics.record_event("CONFLICT", 2.0)
        analytics.record_event("COLLISION", 2.5)
        result = analytics.finalize()
        # 공식: 1 - collisions/(conflicts + collisions) = 1 - 1/3 ≈ 66.7%
        assert result.conflict_resolution_rate_pct == pytest.approx(66.667, abs=0.1)

    def test_max_events_cap(self, analytics):
        for i in range(SimulationAnalytics.MAX_EVENTS + 100):
            analytics.record_event("NEAR_MISS", float(i))
        assert len(analytics.events) == SimulationAnalytics.MAX_EVENTS

    def test_snapshot_recording(self, analytics):
        from src.airspace_control.agents.drone_state import DroneState, FlightPhase
        d = DroneState("D1", np.array([0.0, 0.0, 60.0]), np.zeros(3))
        d.flight_phase = FlightPhase.ENROUTE
        analytics.record_snapshot({"D1": d}, t=1.0)
        assert len(analytics.snapshots) == 1
        assert analytics.snapshots[0]["id"] == "D1"

    def test_energy_efficiency_uses_net_battery_drop(self, analytics):
        from src.airspace_control.agents.drone_state import DroneState, FlightPhase

        d = DroneState("D1", np.array([0.0, 0.0, 60.0]), np.zeros(3), battery_pct=80.0)
        d.flight_phase = FlightPhase.ENROUTE
        d.distance_flown_m = 500.0
        analytics.record_snapshot({"D1": d}, t=1.0)

        d.battery_pct = 78.0
        d.distance_flown_m = 1000.0
        analytics.record_snapshot({"D1": d}, t=6.0)

        result = analytics.finalize(n_drones=1)
        assert result.total_distance_km == pytest.approx(1.0)
        assert result.energy_efficiency_wh_per_km == pytest.approx(1.0)

    def test_rollups_work_when_trajectory_logging_disabled(self):
        from src.airspace_control.agents.drone_state import DroneState, FlightPhase

        analytics = SimulationAnalytics({"logging": {"save_trajectory": False}})
        d = DroneState("D1", np.array([0.0, 0.0, 60.0]), np.zeros(3), battery_pct=90.0)
        d.flight_phase = FlightPhase.ENROUTE
        d.distance_flown_m = 1000.0
        analytics.record_snapshot({"D1": d}, t=1.0)

        result = analytics.finalize(n_drones=1)
        assert result.total_distance_km == pytest.approx(1.0)


@pytest.mark.parametrize("save_events", [True, False])
def test_detail_log_has_no_effect_on_totals(save_events):
    a = SimulationAnalytics({"logging": {"save_events": save_events}})
    a.MAX_EVENTS = 2
    names = [
        "CONFLICT", "CONFLICT", "COLLISION", "NEAR_MISS", "ADVISORY_ISSUED",
        "CLEARANCE_APPROVED", "CLEARANCE_DENIED", "FAILURE_INJECTED", "COMMS_LOSS_INJECTED",
    ]
    for i, name in enumerate(names):
        a.record_event(name, float(i))
    assert len(a.events) == (2 if save_events else 0)
    assert a.live_counts() == {"conflicts": 2, "collisions": 1, "near_misses": 1, "advisories": 1}
    counts = a.event_counts
    assert sum(counts.values()) == len(names)
    counts.clear()
    assert sum(a.event_counts.values()) == len(names)
    result = a.finalize()
    assert result.collision_count == result.near_miss_count == result.advisories_issued == 1
    assert result.clearances_approved == result.clearances_denied == 1
    assert result.failures_injected == result.comms_losses_injected == 1
    assert result.conflict_resolution_rate_pct == pytest.approx(200 / 3)
    assert result.event_details_omitted == len(names) - len(a.events)


def test_snapshot_limit_is_enforced_within_one_batch(analytics):
    from src.airspace_control.agents.drone_state import DroneState

    analytics.MAX_SNAPSHOTS = 1
    drones = {i: DroneState(i, np.zeros(3), np.zeros(3)) for i in ["D1", "D2"]}
    drones["D2"].distance_flown_m = 1500
    analytics.record_snapshot(drones, 0)
    assert len(analytics.snapshots) == 1
    assert analytics.finalize().total_distance_km == pytest.approx(1.5)


def test_absent_samples_do_not_pass_acceptance():
    r = SimulationAnalytics({}).finalize()
    checks = r.check_acceptance({"route_efficiency_max": 1.15, "conflict_resolution_rate_pct": 99.5})
    assert checks["route_efficiency"] is None
    assert checks["conflict_res_rate"] is None
    assert not all(checks.values())
    assert r.to_report_dict()["route_efficiency_mean"] is None
    assert r.to_report_dict()["route_efficiency_max"] is None
    assert r.to_report_dict()["conflict_resolution_rate_pct"] is None
    assert "100.0 %" not in r.summary_table()


def test_configured_rates_and_unobserved_thresholds():
    r = SimulationResult(
        completed_legs=2, conflicts_total=10, total_flight_time_s=3600, duration_s=60,
        near_miss_count=1, clearances_approved=6, clearances_denied=2,
    )
    checks = r.check_acceptance({
        "near_miss_rate_per_100h": 99.9,
        "controller_throughput_min_per_h": 480,
        "emergency_response_p50_s": 2.0,
        "intrusion_detection_p90_s": 5.0,
    })
    assert checks["near_miss_rate_per_100h"] is False
    assert checks["controller_throughput_min_per_h"] is True
    assert checks["emergency_response_p50_s"] is None
    assert checks["intrusion_detection_p90_s"] is None
    assert r.check_acceptance({"near_miss_rate_per_100h": 100})["near_miss_rate_per_100h"] is True
    assert r.check_acceptance({"controller_throughput_min_per_h": 481})["controller_throughput_min_per_h"] is False
    assert r.to_report_dict()["route_efficiency_mean"] == 1.0


def test_simulated_consumption_survives_recharge_and_uses_profile_watt_hours(analytics):
    from src.airspace_control.agents.drone_state import DroneState

    drone = DroneState("D", np.zeros(3), np.zeros(3), battery_pct=90)
    analytics.record_rollups({"D": drone})
    analytics.record_energy_use("D", 4.0)
    drone.battery_pct = 100
    analytics.record_rollups({"D": drone})
    analytics.record_energy_use("D", 1.0)
    drone.battery_pct = 99
    drone.distance_flown_m = 2000
    analytics.record_rollups({"D": drone})
    assert analytics.finalize().energy_efficiency_wh_per_km == pytest.approx(2.5)


def test_no_samples_are_excluded_from_advisory_thresholds(analytics):
    thresholds = {"advisory_latency_p50_s": 0.02}
    assert analytics.finalize().check_acceptance(thresholds)["advisory_latency_p50_s"] is None
    analytics.record_advisory_latency(0.0)
    r = analytics.finalize()
    assert r.check_acceptance(thresholds)["advisory_latency_p50_s"] is True
    assert r.to_report_dict()["advisory_latency_p50"] == 0.0
