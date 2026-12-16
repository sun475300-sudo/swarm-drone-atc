"""
엔진 통합 테스트 — SwarmSimulator + Voronoi 공역 분할

검증 항목:
  1. SwarmSimulator.run() 완주 + SimulationResult 반환
  2. SimulationResult.summary_table() 출력 형식
  3. AirspaceController Voronoi 활성화 (_check_voronoi_conflict)
  4. main.py cmd_simulate 엔드투엔드 (argparse → SwarmSimulator)
"""
from __future__ import annotations

import json
import os
import sys
import types

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

pytestmark = pytest.mark.integration


# ── 1. SwarmSimulator 짧은 실행 ──────────────────────────────

class TestSwarmSimulatorRun:
    def test_run_returns_simulation_result(self):
        from simulation.analytics import SimulationResult
        from simulation.simulator import SwarmSimulator

        sim = SwarmSimulator(seed=0, scenario_cfg={"drones": {"default_count": 5}})
        result = sim.run(duration_s=10.0)
        assert isinstance(result, SimulationResult)

    def test_result_fields_nonnegative(self):
        from simulation.simulator import SwarmSimulator

        sim = SwarmSimulator(seed=1, scenario_cfg={"drones": {"default_count": 5}})
        r = sim.run(duration_s=10.0)
        assert r.collision_count >= 0
        assert r.near_miss_count >= 0
        assert r.conflicts_total >= 0
        assert r.advisories_issued >= 0
        assert 0.0 <= r.conflict_resolution_rate_pct <= 100.0

    def test_result_summary_table_format(self):
        from simulation.simulator import SwarmSimulator

        sim = SwarmSimulator(seed=2, scenario_cfg={"drones": {"default_count": 3}})
        r = sim.run(duration_s=5.0)
        table = r.summary_table()
        assert "KPI" in table
        assert "충돌 수" in table
        assert "┌" in table and "┘" in table


# ── 2. SimulationResult.summary_table() ──────────────────────

class TestSimulationResultSummaryTable:
    def test_summary_table_contains_all_kpis(self):
        from simulation.analytics import SimulationResult

        r = SimulationResult(
            collision_count=0,
            near_miss_count=2,
            conflicts_total=5,
            advisories_issued=5,
            conflict_resolution_rate_pct=100.0,
            route_efficiency_mean=1.05,
            route_efficiency_max=1.12,
            completed_legs=12,
            total_flight_time_s=3600.0,
            total_distance_km=120.5,
            clearances_approved=50,
            clearances_denied=0,
            advisory_latency_samples=5,
            advisory_latency_p50=0.45,
            advisory_latency_p99=1.82,
            seed=42,
            scenario="default",
            duration_s=600.0,
            n_drones=100,
        )
        table = r.summary_table()
        assert "100.0 %" in table
        assert "1.050" in table
        assert "120.500 km" in table
        assert "0.45" in table

    def test_check_acceptance_passes_good_result(self):
        from simulation.analytics import SimulationResult

        r = SimulationResult(
            collision_count=0,
            conflicts_total=20,
            completed_legs=4,
            conflict_resolution_rate_pct=99.8,
            route_efficiency_mean=1.10,
        )
        thresholds = {
            "conflict_resolution_rate_pct": 99.5,
            "route_efficiency_max": 1.15,
        }
        checks = r.check_acceptance(thresholds)
        assert checks["no_collision"] is True
        assert checks["conflict_res_rate"] is True
        assert checks["route_efficiency"] is True

    def test_check_acceptance_fails_collision(self):
        from simulation.analytics import SimulationResult

        r = SimulationResult(collision_count=1)
        checks = r.check_acceptance({})
        assert checks["no_collision"] is False


# ── 3. Voronoi 충돌 감지 ─────────────────────────────────────

class TestVoronoiConflictDetection:
    def _make_controller(self):
        """최소 의존성 AirspaceController 인스턴스 생성"""
        import simpy

        from src.airspace_control.avoidance.resolution_advisory import AdvisoryGenerator
        from src.airspace_control.comms.communication_bus import CommunicationBus
        from src.airspace_control.controller.airspace_controller import AirspaceController
        from src.airspace_control.controller.priority_queue import FlightPriorityQueue
        from src.airspace_control.planning.flight_path_planner import FlightPathPlanner

        env  = simpy.Environment()
        rng  = np.random.default_rng(0)
        bus  = CommunicationBus(env, rng)
        pq   = FlightPriorityQueue()
        bounds = {"x": [-5000, 5000], "y": [-5000, 5000], "z": [0, 200]}
        plan = FlightPathPlanner(airspace_bounds=bounds, no_fly_zones=[])
        adv  = AdvisoryGenerator()
        cfg  = {
            "separation_standards": {
                "lateral_min_m": 50.0,
                "vertical_min_m": 15.0,
                "near_miss_lateral_m": 10.0,
                "conflict_lookahead_s": 90.0,
            },
            "controller": {"max_concurrent_clearances": 10},
        }
        return AirspaceController(env, bus, plan, adv, pq, cfg)

    def test_no_cells_returns_empty(self):
        ctrl = self._make_controller()
        # _voronoi_cells 비어있을 때 → 충돌 없음
        dest = np.array([100.0, 100.0, 50.0])
        result = ctrl._check_voronoi_conflict("drone_A", dest)
        assert result == ""

    def test_point_inside_polygon_detected(self):
        from src.airspace_control.controller.airspace_controller import _point_in_polygon

        # 단위 정사각형 (0,0)-(1,1)
        square = [(0, 0), (1, 0), (1, 1), (0, 1)]
        assert _point_in_polygon(np.array([0.5, 0.5]), square) is True
        assert _point_in_polygon(np.array([1.5, 0.5]), square) is False
        assert _point_in_polygon(np.array([0.1, 0.9]), square) is True

    def test_voronoi_conflict_detected(self):
        ctrl = self._make_controller()

        # 가짜 Voronoi 셀: drone_B가 (0,0)-(200,0)-(200,200)-(0,200) 사각형 소유
        class FakeCell:
            vertices = [(0, 0), (200, 0), (200, 200), (0, 200)]

        ctrl._voronoi_cells = {"drone_B": FakeCell()}

        # drone_A가 drone_B 셀 내부 목적지로 요청
        dest = np.array([100.0, 100.0, 50.0])
        conflict = ctrl._check_voronoi_conflict("drone_A", dest)
        assert conflict == "drone_B"

    def test_own_cell_not_conflict(self):
        ctrl = self._make_controller()

        class FakeCell:
            vertices = [(0, 0), (200, 0), (200, 200), (0, 200)]

        ctrl._voronoi_cells = {"drone_A": FakeCell()}

        # 자신의 셀 내부 → 충돌 없음
        dest = np.array([100.0, 100.0, 50.0])
        conflict = ctrl._check_voronoi_conflict("drone_A", dest)
        assert conflict == ""


# ── 4. main.py cmd_simulate 연기 테스트 ──────────────────────

class TestMainCmdSimulate:
    def test_cmd_simulate_calls_swarm_simulator(self, monkeypatch):
        """cmd_simulate가 SwarmSimulator를 사용하는지 확인"""
        from simulation.analytics import SimulationResult

        called_with = {}

        from unittest.mock import MagicMock

        from simulation.analytics import SimulationAnalytics

        class MockSim:
            def __init__(self, seed, scenario_cfg):
                called_with["seed"] = seed
                called_with["cfg"] = scenario_cfg
                self.analytics = SimulationAnalytics({})
                self._drones = {}
                self.comm_bus = MagicMock(stats={"sent": 0, "delivered": 0, "dropped": 0})

            def run(self, duration_s):
                called_with["duration"] = duration_s
                r = SimulationResult()
                return r

        import simulation.simulator as sim_mod
        monkeypatch.setattr(sim_mod, "SwarmSimulator", MockSim)

        import types

        import main as main_mod

        args = types.SimpleNamespace(
            duration=10.0,
            seed=99,
            drones=5,
            log_level="WARNING",
        )
        main_mod.cmd_simulate(args)

        assert called_with["seed"] == 99
        assert called_with["duration"] == 10.0
        assert called_with["cfg"]["drones"]["default_count"] == 5


class TestMainCmdOpsReport:
    def test_cmd_ops_report_exports_bundle(self, tmp_path):
        import main as main_mod

        args = types.SimpleNamespace(
            scenario="ops_smoke",
            seed=7,
            city="Seoul",
            hour=18,
            base_demand=130,
            capacity=175,
            window_sec=45.0,
            green_threshold=0.82,
            yellow_threshold=0.6,
            stem="ops-smoke",
            out_dir=str(tmp_path),
            log_level="WARNING",
        )

        main_mod.cmd_ops_report(args)

        json_path = tmp_path / "ops-smoke.json"
        markdown_path = tmp_path / "ops-smoke.md"
        manifest_path = tmp_path / "ops-smoke.manifest.json"
        assert json_path.exists()
        assert markdown_path.exists()
        assert manifest_path.exists()

        report = json.loads(json_path.read_text(encoding="utf-8"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert report["meta"]["scenario"] == "ops_smoke"
        assert report["meta"]["input_contract_version"] == "phase180.report_inputs.v1"
        assert report["scenario"]["seed"] == 7
        assert report["observability"]["linked"] is True
        assert report["performance"]["samples"] >= 1
        assert manifest["files"]["markdown"] == "ops-smoke.md"
        assert manifest["input_contract_version"] == "phase180.report_inputs.v1"


@pytest.mark.parametrize("duration", [0.75, 22.0, 22.75])
@pytest.mark.parametrize("save_trajectory", [True, False])
def test_final_totals_include_last_partial_sample(duration, save_trajectory):
    from simulation.simulator import SwarmSimulator

    cfg = {"drones": {"default_count": 3}, "logging": {"save_trajectory": save_trajectory}}
    sim = SwarmSimulator(seed=42, scenario_cfg=cfg)
    result = sim.run(duration_s=duration)
    drones = sim._drones.values()
    assert result.total_distance_km == pytest.approx(sum(d.distance_flown_m for d in drones) / 1000)
    assert result.total_flight_time_s == pytest.approx(sum(d.flight_time_s for d in drones))
    if not save_trajectory:
        assert sim.analytics.snapshots == []


@pytest.mark.parametrize("duration", [0, -0.5, float("inf"), float("nan")])
def test_invalid_duration_fails_before_spawning(duration, monkeypatch):
    from simulation.simulator import SwarmSimulator

    sim = SwarmSimulator(scenario_cfg={"drones": {"default_count": 1}})
    monkeypatch.setattr(sim, "_spawn_drones", lambda: pytest.fail("invalid duration was accepted"))
    with pytest.raises(ValueError, match="duration"):
        sim.run(duration)


@pytest.mark.parametrize("mode", ["deny", "lost", "waiting"])
def test_no_simulated_departure_without_approval(monkeypatch, mode):
    from simulation.simulator import SwarmSimulator
    from src.airspace_control.agents.drone_state import FlightPhase

    sim = SwarmSimulator(seed=42, scenario_cfg={"drones": {"default_count": 5}})
    if mode == "deny":
        monkeypatch.setattr(sim.controller, "_check_voronoi_conflict", lambda *_: "occupied")
    elif mode == "lost":
        sim.comm_bus.packet_loss_rate = 1.0
    else:
        monkeypatch.setattr(sim.controller, "_process_clearances", lambda *_: None)
    result = sim.run(40)
    assert result.clearances_approved == 0
    if mode == "deny":
        assert result.clearances_denied > 0
    if mode == "waiting":
        assert 0 < len(sim.controller._pending) <= 5
    assert all(d.flight_phase == FlightPhase.GROUNDED for d in sim._drones.values())
    assert result.total_distance_km == result.total_flight_time_s == 0
    assert result.departures == 0


def test_current_clearance_is_required_and_consumed_once():
    from simulation.simulator import SwarmSimulator
    from src.airspace_control.agents.drone_state import FlightPhase
    from src.airspace_control.comms.communication_bus import CommMessage
    from src.airspace_control.comms.message_types import ClearanceResponse

    sim = SwarmSimulator(seed=42, scenario_cfg={"drones": {"default_count": 1}})
    sim._spawn_drones()
    drone = sim._drones["DR000"]
    sim.env.run(until=40)
    assert drone.flight_phase == FlightPhase.GROUNDED
    assert len(sim.controller._pending) == 1
    req = sim.controller._pending[0]
    callback = sim.comm_bus._subscribers[drone.drone_id][0]

    def respond(request_time, *, assigned=None, name="DR000", sender="CONTROLLER", reason="", issued=40, approved=True):
        response = ClearanceResponse(
            name, approved, [drone.goal.copy()] if assigned is None else assigned,
            (30, 120), issued, reason=reason, request_timestamp_s=request_time,
        )
        callback(CommMessage(sender, "DR000", response, 40, "clearance"))

    respond(None, reason="reroute_conflict_avoidance")
    respond(req.timestamp_s - 1)
    respond(req.timestamp_s, name="DR001")
    respond(req.timestamp_s, issued=None)
    respond(req.timestamp_s, issued=float("nan"))
    respond(req.timestamp_s, approved="false")
    respond(req.timestamp_s, sender="DR001")
    respond(req.timestamp_s, assigned=[np.array([0, np.nan, 50])])
    respond(req.timestamp_s, assigned=[])
    assert drone.flight_phase == FlightPhase.GROUNDED
    respond(req.timestamp_s)
    assert drone.flight_phase == FlightPhase.TAKEOFF
    respond(req.timestamp_s)
    assert sim.analytics.finalize().departures == 1


def test_expired_approval_cannot_release_newer_request():
    from simulation.simulator import SwarmSimulator
    from src.airspace_control.agents.drone_state import FlightPhase
    from src.airspace_control.comms.communication_bus import CommMessage
    from src.airspace_control.comms.message_types import ClearanceResponse

    sim = SwarmSimulator(seed=42, scenario_cfg={
        "drones": {"default_count": 1}, "controller": {"clearance_timeout_s": 2.0},
    })
    sim._spawn_drones()
    sim.env.run(until=60)
    drone = sim._drones["DR000"]
    assert len(sim.controller._pending) >= 2
    first = sim.controller._pending[0]
    response = ClearanceResponse(
        first.drone_id, True, [drone.goal.copy()], (30, 120), 60, request_timestamp_s=first.timestamp_s,
    )
    sim.comm_bus._subscribers["DR000"][0](CommMessage("CONTROLLER", "DR000", response, 60, "clearance"))
    assert drone.flight_phase == FlightPhase.GROUNDED
    assert sim.analytics.event_counts["CLEARANCE_TIMEOUT"] >= 1


def test_each_actual_departure_follows_matching_controller_approval():
    from simulation.simulator import SwarmSimulator

    sim = SwarmSimulator(seed=42, scenario_cfg={"drones": {"default_count": 12}})
    result = sim.run(45)
    approvals = set()
    for event in sim.analytics.events:
        if event["type"] == "CLEARANCE_APPROVED":
            approvals.add((event["drone_id"], event["request_timestamp_s"]))
        elif event["type"] == "DEPARTURE":
            approvals.remove((event["drone_id"], event["request_timestamp_s"]))
    assert 0 < result.departures <= result.clearances_approved
    assert result.clearances_approved - len(approvals) == result.departures


def test_incremental_and_batch_runs_have_same_counters_and_positions():
    from simulation.simulator import SwarmSimulator
    from simulation.ws_bridge import _build_snapshot

    cfg = {"drones": {"default_count": 12}}
    batch = SwarmSimulator(seed=42, scenario_cfg=cfg)
    batch.run(55)
    stream = SwarmSimulator(seed=42, scenario_cfg=cfg)
    stream.start()
    for tick in range(1, 551):
        stream.env.run(until=tick / 10)
    assert _build_snapshot(stream, {}) == _build_snapshot(batch, {})
    assert len(stream.analytics.snapshots) > 0
    with pytest.raises(RuntimeError):
        stream.start()


def test_timed_state_cannot_end_randomly_before_deadline():
    from types import SimpleNamespace

    from simulation.drone_agent import DroneAgent
    from src.airspace_control.agents.drone_state import DroneState, FlightPhase

    d = DroneState("D", np.zeros(3), np.zeros(3), goal=np.ones(3), flight_phase=FlightPhase.EVADING)
    d.evade_end_s = 10.0
    sim = SimpleNamespace(rng=SimpleNamespace(random=lambda: 0.0))
    agent = DroneAgent.__new__(DroneAgent)
    agent._state_machine(d, 0.1, None, np.zeros(3), np.zeros(3), 9.9, sim)
    assert d.flight_phase == FlightPhase.EVADING
    agent._state_machine(d, 0.1, None, np.zeros(3), np.zeros(3), 10.0, sim)
    assert d.flight_phase == FlightPhase.ENROUTE
