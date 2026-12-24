"""Phase 7 — airspace_controller _update_drone_state NaN/None 가드 회귀.

defense in depth: ws_bridge·SITL·외부 텔레메트리 통합 시 NaN/None position/velocity 가
내부 CommBus 직접 호출 경로(`_on_message` → `_update_drone_state`)로 흘러도 silent NaN
전파를 차단해야 한다. fastapi WS 진입 검증(_normalize_live_telemetry)은 별도 경로.
"""

from __future__ import annotations

import math

import numpy as np
import simpy

from src.airspace_control.avoidance.resolution_advisory import AdvisoryGenerator
from src.airspace_control.comms.communication_bus import CommunicationBus
from src.airspace_control.comms.message_types import TelemetryMessage
from src.airspace_control.controller.airspace_controller import AirspaceController
from src.airspace_control.controller.priority_queue import FlightPriorityQueue
from src.airspace_control.planning.flight_path_planner import FlightPathPlanner


def _make_controller() -> AirspaceController:
    """실제 AirspaceController (test_airspace_controller.py 픽스처와 동일 구성)."""
    env = simpy.Environment()
    bus = CommunicationBus(
        env, rng=np.random.default_rng(42), latency_ms_mean=0.0, latency_ms_std=0.0
    )
    planner = FlightPathPlanner(
        airspace_bounds={"x": [-2000, 2000], "y": [-2000, 2000], "z": [0, 200]},
        no_fly_zones=[],
        grid_resolution_m=50.0,
        cruise_altitude_m=60.0,
    )
    cfg = {
        "separation_standards": {
            "lateral_min_m": 50.0,
            "vertical_min_m": 15.0,
            "near_miss_lateral_m": 10.0,
            "conflict_lookahead_s": 90.0,
        },
        "controller": {"max_concurrent_clearances": 10},
        "airspace": {"bounds_km": {"x": [-2, 2]}},
    }
    return AirspaceController(
        env=env,
        comm_bus=bus,
        planner=planner,
        advisory_gen=AdvisoryGenerator(),
        priority_queue=FlightPriorityQueue(),
        config=cfg,
    )


def _tm(drone_id: str, position, velocity, timestamp: float = 0.5) -> TelemetryMessage:
    return TelemetryMessage(
        drone_id=drone_id,
        timestamp_s=timestamp,
        position=position,
        velocity=velocity,
        battery_pct=80.0,
        flight_phase="ENROUTE",
    )


class TestUpdateDroneStateNaNGuard:
    """_update_drone_state NaN/None 가드 회귀."""

    def test_valid_telemetry_accepted(self) -> None:
        """정상 텔레메트리는 등록되어야 함 (기준선)."""
        ctrl = _make_controller()
        ctrl._update_drone_state(
            _tm("D001", [100.0, 200.0, 50.0], [5.0, 0.0, 0.0])
        )
        assert "D001" in ctrl._active_drones

    def test_none_position_dropped(self) -> None:
        ctrl = _make_controller()
        ctrl._update_drone_state(_tm("D002", None, [5.0, 0.0, 0.0]))
        assert "D002" not in ctrl._active_drones

    def test_none_velocity_dropped(self) -> None:
        ctrl = _make_controller()
        ctrl._update_drone_state(_tm("D003", [100.0, 200.0, 50.0], None))
        assert "D003" not in ctrl._active_drones

    def test_nan_position_dropped(self) -> None:
        ctrl = _make_controller()
        ctrl._update_drone_state(
            _tm("D004", [math.nan, 200.0, 50.0], [5.0, 0.0, 0.0])
        )
        assert "D004" not in ctrl._active_drones

    def test_nan_velocity_dropped(self) -> None:
        ctrl = _make_controller()
        ctrl._update_drone_state(
            _tm("D005", [100.0, 200.0, 50.0], [math.nan, 0.0, 0.0])
        )
        assert "D005" not in ctrl._active_drones

    def test_inf_position_dropped(self) -> None:
        ctrl = _make_controller()
        ctrl._update_drone_state(
            _tm("D006", [math.inf, 200.0, 50.0], [5.0, 0.0, 0.0])
        )
        assert "D006" not in ctrl._active_drones

    def test_short_position_dropped(self) -> None:
        """2D position (3차원 미만)은 거부."""
        ctrl = _make_controller()
        ctrl._update_drone_state(
            _tm("D007", [100.0, 200.0], [5.0, 0.0, 0.0])
        )
        assert "D007" not in ctrl._active_drones

    def test_update_existing_drone_with_nan_ignored(self) -> None:
        """기존 등록 드론에 NaN 텔레메트리 와도 기존 position 보존."""
        ctrl = _make_controller()
        # 1st: 정상 등록
        ctrl._update_drone_state(
            _tm("D008", [100.0, 200.0, 50.0], [5.0, 0.0, 0.0], timestamp=0.5)
        )
        orig_pos = ctrl._active_drones["D008"].position.copy()
        # 2nd: NaN 도착 → 무시
        ctrl._update_drone_state(
            _tm("D008", [math.nan, math.nan, math.nan], [0.0, 0.0, 0.0], timestamp=1.5)
        )
        # 원래 position 보존
        np.testing.assert_array_equal(ctrl._active_drones["D008"].position, orig_pos)

    def test_partial_nan_velocity_dropped(self) -> None:
        """velocity 한 성분만 NaN 이어도 거부 (np.all 가드)."""
        ctrl = _make_controller()
        ctrl._update_drone_state(
            _tm("D009", [100.0, 200.0, 50.0], [5.0, math.nan, 0.0])
        )
        assert "D009" not in ctrl._active_drones


def test_first_message_has_real_charge_and_rejected_updates_leave_it_intact():
    ctrl = _make_controller()
    tm = _tm("D010", [1, 2, 60], [3, 4, 0])
    tm.battery_pct = 71
    ctrl._update_drone_state(tm)
    d = ctrl._active_drones["D010"]
    assert d.battery_pct == 71
    for field, value in [
        ("position", [0, 1, 2, 3]), ("position", [[1, 2, 3]]),
        ("velocity", ["invalid", 0, 0]), ("velocity", None),
        ("battery_pct", float("nan")), ("battery_pct", 110),
        ("timestamp_s", float("inf")), ("timestamp_s", float("nan")),
        ("flight_phase", "UNKNOWN"), ("flight_phase", None),
    ]:
        update = _tm("D010", [20, 30, 60], [0, 0, 0], timestamp=2)
        setattr(update, field, value)
        ctrl._update_drone_state(update)
        assert d.last_update_s == 0.5 and d.battery_pct == 71
        np.testing.assert_array_equal(d.position, [1, 2, 60])


def test_role_is_carried_over_during_simulation():
    from simulation.simulator import SwarmSimulator

    sim = SwarmSimulator(seed=42, scenario_cfg={"drones": {"default_count": 12}})
    sim.run(duration_s=2)
    for name, d in sim._drones.items():
        assert sim.controller._active_drones[name].profile_name == d.profile_name
