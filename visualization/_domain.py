"""
시뮬레이션 상태 도메인 객체.

SimState: Dash 시각화와 백그라운드 시뮬레이션 스레드가 공유하는 스레드-안전 상태.
"""

from __future__ import annotations

import threading

import numpy as np

from simulation.event_timeline import EventTimeline
from simulation.multi_controller import MultiControllerManager
from simulation.scenario_runner import scenario_config
from simulation.simulator import SwarmSimulator
from simulation.sla_monitor import SLAMonitor
from simulation.threat_assessment import ThreatAssessmentEngine
from simulation.weather import ConstantWind, WindModel
from src.airspace_control.agents.drone_state import DroneState
from visualization._scene_traces import BOUNDS_M, CRUISE_ALT
from visualization.metrics_stream import MetricsCollector


class SimState:
    """스레드 공유 시뮬레이션 상태. 비행은 SwarmSimulator가 맡고, 여기서는 화면에 필요한 값을 붙인다."""

    WIND_SWITCH = np.array([2.0, -1.5, 0.0])  # 화면의 바람 스위치가 더하는 바람 (m/s)

    def __init__(self) -> None:
        """인스턴스를 초기화한다."""
        self.lock = threading.Lock()
        self.engine: SwarmSimulator | None = None
        self.trail_len = 40
        self.dt = 0.1
        self.running = False
        self.n_drones = 30
        self.speed_multiplier = 1.0  # 시뮬레이션 속도 배율 (0.25x ~ 5x)
        self.show_apf_field = False  # APF 벡터 필드 표시 여부
        self.max_tick_history = 300
        self._scenario_wind: list[WindModel] = []
        self._clear()

    def _clear(self) -> None:
        self.t = 0.0
        self.trails: dict[str, list[tuple]] = {}
        self.metrics = MetricsCollector(max_history=600)
        self.threat_engine = ThreatAssessmentEngine()
        self.threat_matrix: dict = {}
        self.sector_mgr = MultiControllerManager(bounds=BOUNDS_M, n_sectors=4)
        self.sla_monitor = SLAMonitor()
        self.sla_violations: list = []
        self.timeline = EventTimeline()
        self.tick_times_ms: list[float] = []

    @property
    def drones(self) -> dict[str, DroneState]:
        """현재 비행 중이거나 대기 중인 모든 드론."""
        return self.engine._drones if self.engine else {}

    @property
    def wind(self) -> np.ndarray:
        """순항 고도의 바람 벡터 (m/s)."""
        return self.engine.wind_at(np.array([0.0, 0.0, CRUISE_ALT]), self.t) if self.engine else np.zeros(3)

    def _count(self, event: str) -> int:
        return self.engine.analytics.event_counts.get(event, 0) if self.engine else 0

    @property
    def conflicts(self) -> int:
        """누적 충돌 위험 기록."""
        return self._count("CONFLICT")

    @property
    def near_misses(self) -> int:
        """누적 근접 기록."""
        return self._count("NEAR_MISS")

    @property
    def collisions(self) -> int:
        """누적 충돌 기록."""
        return self._count("COLLISION")

    @property
    def advisories(self) -> int:
        """누적 회피 권고."""
        return self._count("ADVISORY_ISSUED")

    def set_wind(self, on: bool) -> None:
        """시나리오의 바람에 화면 스위치의 바람을 더하거나 뺀다."""
        x, y, _ = self.WIND_SWITCH
        extra = [ConstantWind(float(np.hypot(x, y)), float(np.degrees(np.arctan2(y, x))))] if on else []
        self.engine.wind_models = [*self._scenario_wind, *extra]

    def reset(self, n_drones: int | None = None, scenario: str = "default") -> None:
        """같은 시드로 새 시뮬레이션을 준비한다. 시나리오는 바람·고장·침입 같은 조건을 정한다."""
        if n_drones is not None:
            self.n_drones = n_drones
        cfg = {} if scenario == "default" else scenario_config(scenario)
        cfg["drones"] = {**cfg.get("drones", {}), "default_count": self.n_drones}
        cfg["logging"] = {"save_trajectory": False, "save_events": False}
        engine = SwarmSimulator(scenario_cfg=cfg, seed=42)
        engine.start()
        with self.lock:
            self.engine = engine
            self._scenario_wind = list(engine.wind_models)
            self._clear()
