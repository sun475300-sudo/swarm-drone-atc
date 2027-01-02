"""
군집드론 공역통제 메인 시뮬레이터
==================================
SimPy 기반 이산 이벤트 시뮬레이션.

구성 요소:
  SwarmSimulator   — 최상위 오케스트레이터
  _DroneAgent      — 드론 1기의 10 Hz SimPy 프로세스

실행 예시:
  from simulation.simulator import SwarmSimulator
  sim = SwarmSimulator("config/default_simulation.yaml")
  result = sim.run()
  print(result.to_dict())
"""

from __future__ import annotations

import itertools
import logging
import os
import sys

import numpy as np
import simpy
import yaml

# 프로젝트 루트를 sys.path에 추가 (직접 실행 지원)
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from simulation.analytics import SimulationAnalytics, SimulationResult
from simulation.apf_engine.apf import (
    APFState,
    batch_compute_forces,
)
from simulation.cbs_planner.cbs import GRID_RESOLUTION
from simulation.drone_agent import DroneAgent as _DroneAgent
from simulation.encounters import place_encounters
from simulation.spatial_hash import SpatialHash
from simulation.weather import WindModel, build_wind_models
from src.airspace_control.agents.drone_profiles import DRONE_PROFILES
from src.airspace_control.agents.drone_state import (
    CommsStatus,
    DroneState,
    FailureType,
    FlightPhase,
)
from src.airspace_control.avoidance.resolution_advisory import AdvisoryGenerator
from src.airspace_control.comms.communication_bus import CommMessage, CommunicationBus
from src.airspace_control.comms.message_types import (
    ClearanceRequest,
)
from src.airspace_control.controller.airspace_controller import AirspaceController
from src.airspace_control.controller.priority_queue import FlightPriorityQueue
from src.airspace_control.planning.flight_path_planner import FlightPathPlanner

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# 유틸리티
# ─────────────────────────────────────────────────────────────


def _load_yaml(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _drone_to_apf(d: DroneState) -> APFState:
    return APFState(
        position=d.position.copy(),
        velocity=d.velocity.copy(),
        drone_id=d.drone_id,
    )



# ─────────────────────────────────────────────────────────────
# 메인 시뮬레이터
# ─────────────────────────────────────────────────────────────


class SwarmSimulator:
    """
    군집드론 공역통제 메인 시뮬레이터.

    Parameters
    ----------
    config_path:  default_simulation.yaml 경로
    scenario_cfg: 시나리오 오버라이드 dict (None이면 기본값 사용)
    seed:         재현성 시드
    """

    LANDING_PADS = {
        "PAD_NW": np.array([-3000.0, 3000.0, 0.0]),
        "PAD_NE": np.array([3000.0, 3000.0, 0.0]),
        "PAD_SW": np.array([-3000.0, -3000.0, 0.0]),
        "PAD_SE": np.array([3000.0, -3000.0, 0.0]),
        "PAD_CENTER": np.array([0.0, 0.0, 0.0]),
    }
    NFZ = [{"center": np.array([0.0, 0.0, 60.0]), "radius_m": 600.0}]

    def __init__(
        self,
        config_path: str = "config/default_simulation.yaml",
        scenario_cfg: dict | None = None,
        seed: int = 42,
    ) -> None:
        """인스턴스를 초기화한다."""
        self.seed = seed
        self.rng = np.random.default_rng(seed)

        # YAML 로드
        base_cfg_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), config_path)
        if not os.path.exists(base_cfg_path):
            base_cfg_path = config_path
        if not os.path.exists(base_cfg_path):
            logger.warning("Config file not found: %s — using defaults", base_cfg_path)
        self.cfg: dict = _load_yaml(base_cfg_path) if os.path.exists(base_cfg_path) else {}
        if scenario_cfg:
            self._deep_merge(self.cfg, scenario_cfg)

        # 공역 경계
        bounds_km = self.cfg.get("airspace", {}).get("bounds_km", {})
        self.bounds_m = abs(float(bounds_km.get("x", [-5, 5])[1])) * 1000.0
        # 착륙 패드를 공역 크기에 맞춰 지오펜스(경계의 90%) 안쪽으로 축소한다.
        # 기본 10 km 공역(±5 km)에서는 배율 1.0이라 기존 ±3 km 배치와 같다.
        pad_scale = min(1.0, 0.6 * self.bounds_m / 3000.0)
        self.landing_pads = {name: pad * pad_scale for name, pad in self.LANDING_PADS.items()}

        # SimPy
        self.env = simpy.Environment()

        # 서브시스템
        comms_cfg = self.cfg.get("drones", {})
        self.comm_bus = CommunicationBus(
            env=self.env,
            rng=self.rng,
            latency_ms_mean=20.0,
            packet_loss_rate=float(np.clip(float(self.cfg.get("comms_loss_rate", 0.0)), 0.0, 1.0)),
            comm_range_m=float(comms_cfg.get("comm_range_m", 2000.0)),
        )
        airspace_bounds = {
            "x": [-self.bounds_m, self.bounds_m],
            "y": [-self.bounds_m, self.bounds_m],
            "z": [0.0, 120.0],
        }
        self.planner = FlightPathPlanner(
            airspace_bounds=airspace_bounds,
            no_fly_zones=list(self.NFZ),  # 동적 구역이 다른 시뮬레이션으로 새지 않도록 복사
        )
        self.advisory_gen = AdvisoryGenerator(
            separation_lateral_m=float(self.cfg.get("separation_standards", {}).get("lateral_min_m", 50.0)),
            separation_vertical_m=float(self.cfg.get("separation_standards", {}).get("vertical_min_m", 15.0)),
            min_altitude_m=float(self.cfg.get("drones", {}).get("min_altitude_m", 30.0)),
        )
        self._slot_spacing_m = float(comms_cfg.get("launch_spacing_m", 75.0))
        self._sep_lateral = float(
            self.cfg.get("separation_standards", {}).get("lateral_min_m", 50.0))
        self._sep_vertical = float(
            self.cfg.get("separation_standards", {}).get("vertical_min_m", 15.0))
        self._near_miss_m = float(
            self.cfg.get("separation_standards", {}).get("near_miss_lateral_m", 10.0))
        self.priority_queue = FlightPriorityQueue()
        self.analytics = SimulationAnalytics(self.cfg)
        self.controller = AirspaceController(
            env=self.env,
            comm_bus=self.comm_bus,
            planner=self.planner,
            advisory_gen=self.advisory_gen,
            priority_queue=self.priority_queue,
            config=self.cfg,
            analytics=self.analytics,
        )
        self.wind_models: list[WindModel] = build_wind_models(self.cfg.get("weather", {}), self.rng)

        # APF 힘 캐시 (배치 계산 → 각 드론 프로세스 참조)
        self.apf_forces: dict[str, np.ndarray] = {}

        # 고장 주입 설정
        fi = self.cfg.get("failure_injection", {})
        self._failure_rate: float = float(fi.get("drone_failure_rate", 0.0))
        self._comms_loss_rate: float = float(fi.get("comms_loss_rate", 0.0))
        self._failure_window = (float(fi.get("start_s", 0.0)), float(fi.get("end_s", np.inf)))
        types = fi.get("failure_types") or {"MOTOR_FAILURE": 1, "BATTERY_CRITICAL": 1, "GPS_LOSS": 1}
        self._failure_types_pool = [FailureType[name] for name in types]
        weights = np.array(list(types.values()), dtype=float)
        self._failure_weights = weights / weights.sum()
        self._comms_outages: dict = fi.get("comms_outages", {})

        # Ablation 토글 (Phase 286): 안전망 계층을 선택적으로 비활성화.
        # 미설정 시 모든 계층 활성 — 기존 동작과 완전 동일.
        abl = self.cfg.get("ablation", {})
        self._ablate_apf: bool = bool(abl.get("disable_apf", False))

        # 드론 관리
        self._drones: dict[str, DroneState] = {}
        self._n_drones = int(self.cfg.get("drones", {}).get("default_count", 30))
        if self._n_drones < 1:
            raise ValueError("default_count must be positive")
        self._new_ids = (f"DR{i:03d}" for i in itertools.count(self._n_drones))

        self._scenario_name = str(self.cfg.get("scenario", {}).get("name", "default"))

        self._started = False

    # ── 공개 API ─────────────────────────────────────────────

    def start(self) -> None:
        """Register the same simulated processes for batch runs and streaming."""
        if self._started:
            raise RuntimeError("This simulation has already started")
        self._started = True
        self._spawn_drones()
        self.analytics.record_rollups(self._drones)
        self.env.process(self.controller.run())
        self.env.process(self._apf_batch_loop())
        self.env.process(self._analytics_loop())
        if self._failure_rate > 0 or self._comms_loss_rate > 0:
            self.env.process(self._failure_injection_loop())
        if self._comms_outages:
            low, high = self._comms_outages["drone_count"]
            count = min(int(self.rng.integers(low, high + 1)), len(self._drones))
            for drone_id in self.rng.choice(list(self._drones), count, replace=False):
                self.env.process(self._comms_outage(self._drones[drone_id]))

    def run(self, duration_s: float | None = None) -> SimulationResult:
        """메인 실행 루프를 수행한다."""
        dur = (
            float(self.cfg.get("simulation", {}).get("duration_minutes", 10)) * 60.0
            if duration_s is None else float(duration_s)
        )
        if not np.isfinite(dur) or dur <= 0:
            raise ValueError("duration_s must be finite and positive")

        self.start()
        self.env.run(until=dur)
        # SimPy stops before events at the deadline. Include the last partial
        # interval without advancing the clock or duplicating one-second events.
        self.analytics.record_rollups(self._drones)

        # 컨트롤러/통신 통계 기록
        self.analytics.record_controller_stats(
            cbs_attempts=self.controller._cbs_attempts,
            cbs_successes=self.controller._cbs_successes,
            astar_count=self.controller._astar_count,
            clearances_per_sec=self.controller._clearances_per_sec,
        )
        comm_stats = self.comm_bus.stats
        self.analytics.record_comm_stats(
            sent=comm_stats["sent"],
            delivered=comm_stats["delivered"],
            dropped=comm_stats["dropped"],
        )

        return self.analytics.finalize(
            seed=self.seed,
            scenario=self._scenario_name,
            duration_s=dur,
            n_drones=self._n_drones,
        )

    # ── 드론 스폰 ────────────────────────────────────────────

    def _spawn_drones(self) -> None:
        dt = 1.0 / float(self.cfg.get("simulation", {}).get("time_step_hz", 10))
        drones_cfg = self.cfg.get("drones", {})
        mix = drones_cfg.get("profile_weights") or {
            "COMMERCIAL_DELIVERY": 0.55, "SURVEILLANCE": 0.25, "EMERGENCY": 0.10, "RECREATIONAL": 0.10,
        }
        if unknown := mix.keys() - DRONE_PROFILES.keys():
            raise ValueError(f"unknown drone profile: {sorted(unknown)}")
        profiles, weights = list(mix), np.array(list(mix.values()), dtype=float)
        weights /= weights.sum()
        pad_list = list(self.landing_pads.values())
        pad_count = max(1, len(pad_list))
        slots_per_pad = int(np.ceil(self._n_drones / pad_count))
        grid_width = max(1, int(np.ceil(np.sqrt(slots_per_pad))))
        configured_spacing_m = float(self.cfg.get("drones", {}).get("launch_spacing_m", 75.0))
        grid_center = (grid_width - 1) / 2.0
        usable_half_extent = max(1.0, self.bounds_m - 300.0)
        launch_spacing_m = (
            min(configured_spacing_m, usable_half_extent / grid_center)
            if grid_center > 0.0
            else configured_spacing_m
        )
        grid_extent_m = grid_center * launch_spacing_m

        scenario_drones = self.cfg.get("scenario", {}).get("drones", {})
        n_rogue = int(scenario_drones.get("n_rogue", 0))
        first_departure = np.zeros(self._n_drones)
        if arrival_rate := float(drones_cfg.get("arrival_rate_per_min", 0.0)):
            first_departure = np.cumsum(self.rng.exponential(60.0 / arrival_rate, self._n_drones))
        first_departure[:n_rogue] = float(scenario_drones.get("rogue_start_s", 0.0))

        for i in range(self._n_drones):
            pad = pad_list[i % pad_count].copy()
            pad[:2] = np.clip(
                pad[:2],
                -self.bounds_m + 300.0 + grid_extent_m,
                self.bounds_m - 300.0 - grid_extent_m,
            )
            slot_idx = i // pad_count
            row, col = divmod(slot_idx, grid_width)
            jitter = np.array(
                [
                    (col - grid_center) * launch_spacing_m,
                    (row - grid_center) * launch_spacing_m,
                    0.0,
                ],
                dtype=float,
            )
            jitter[:2] += self.rng.uniform(-launch_spacing_m * 0.05, launch_spacing_m * 0.05, 2)
            start = pad + jitter
            start[2] = 0.0
            start[:2] = np.clip(start[:2], -self.bounds_m + 300, self.bounds_m - 300)

            profile = str(self.rng.choice(profiles, p=weights))
            if i < n_rogue:
                profile = "ROGUE"

            drone = DroneState(
                drone_id=f"DR{i:03d}",
                position=start.copy(),
                velocity=np.zeros(3),
                profile_name=profile,
                flight_phase=FlightPhase.GROUNDED,
                battery_pct=float(self.rng.uniform(70, 100)),
            )
            self._assign_goal(drone)
            self._drones[drone.drone_id] = drone

            agent = _DroneAgent(self.env, drone, self, dt, not_before_s=float(first_departure[i]))
            self.env.process(agent.run())
        if encounters := self.cfg.get("encounters"):
            place_encounters(self, encounters)

    def add_drone(self, drone_id: str | None = None, position: np.ndarray | None = None,
                  profile: str = "COMMERCIAL_DELIVERY") -> DroneState:
        """시뮬레이션 중 드론 동적 추가."""
        dt = 1.0 / float(self.cfg.get("simulation", {}).get("time_step_hz", 10))
        if drone_id is None:
            drone_id = next(i for i in self._new_ids if i not in self._drones)
        elif drone_id in self._drones:
            raise ValueError(f"Drone {drone_id} already exists")
        if position is None:
            pad_list = list(self.landing_pads.values())
            position = pad_list[self.rng.integers(len(pad_list))].copy()
            position[2] = 0.0

        drone = DroneState(
            drone_id=drone_id,
            position=position.copy(),
            velocity=np.zeros(3),
            profile_name=profile,
            flight_phase=FlightPhase.GROUNDED,
            battery_pct=float(self.rng.uniform(70, 100)),
        )
        self._assign_goal(drone)
        self._drones[drone.drone_id] = drone
        self._n_drones += 1

        agent = _DroneAgent(self.env, drone, self, dt)
        self.env.process(agent.run())
        return drone

    def remove_drone(self, drone_id: str) -> bool:
        """시뮬레이션 중 드론 동적 제거 (착륙 처리)."""
        drone = self._drones.get(drone_id)
        if drone is None:
            return False
        drone.flight_phase = FlightPhase.GROUNDED
        drone.velocity = np.zeros(3)
        del self._drones[drone_id]
        self._n_drones -= 1
        return True

    def _free_slot(self, pad: np.ndarray, drone: DroneState) -> np.ndarray:
        """착륙장 둘레의 자리 중 서 있는 기체나 먼저 배정받은 기체와 겹치지 않는 가장 가까운 자리."""
        others = [d for d in self._drones.values() if d is not drone]
        taken = [d.goal for d in others if d.goal is not None] + [d.position for d in others if not d.is_airborne]
        if not taken:
            return pad.copy()
        taken_xy = np.array(taken)[:, :2]
        rings = int(np.ceil(np.sqrt(len(taken)))) + 1
        steps = np.arange(-rings, rings + 1) * self._slot_spacing_m
        offsets = np.array([(x, y) for x in steps for y in steps])
        for offset in offsets[np.argsort(np.hypot(*offsets.T), kind="stable")]:
            slot = pad.copy()
            slot[:2] += offset
            if (
                np.abs(slot[:2]).max() <= self.bounds_m - 300.0
                and not self.planner.in_no_fly_zone(slot)
                and np.hypot(*(taken_xy - slot[:2]).T).min() >= self._sep_lateral
            ):
                return slot
        logger.warning("No free landing slot near %s for %s", pad[:2], drone.drone_id)
        return pad.copy()

    def _assign_goal(self, drone: DroneState) -> None:
        pad_list = list(self.landing_pads.values())
        goal = pad_list[self.rng.integers(len(pad_list))].copy()
        for _ in range(10):
            if np.linalg.norm(goal[:2] - drone.position[:2]) > 1500:
                break
            goal = pad_list[self.rng.integers(len(pad_list))].copy()
        goal[2] = 60.0  # 순항 고도
        # 금지구역 안의 착륙장(기본 설정의 중앙 착륙장)은 구역 밖 지점으로 바꾼다
        if self.planner.in_no_fly_zone(goal):
            goal[0] += float(self.rng.choice([-900.0, 900.0]))
        goal = self._free_slot(goal, drone)
        # 범위 클램핑
        goal[0] = float(np.clip(goal[0], -self.bounds_m + 200, self.bounds_m - 200))
        goal[1] = float(np.clip(goal[1], -self.bounds_m + 200, self.bounds_m - 200))
        drone.goal = goal
        drone.planned_distance_m = float(np.linalg.norm(goal - drone.position))
        drone.leg_start_distance_m = drone.distance_flown_m  # 이 구간의 실제거리 기준점
        self.analytics.record_planned_distance(drone.drone_id, drone.planned_distance_m)

    def wind_at(self, position: np.ndarray, t: float) -> np.ndarray:
        """모든 바람 모델을 합친 해당 위치의 바람 벡터 (m/s)"""
        return sum((m.get_wind_vector(position, t) for m in self.wind_models), np.zeros(3))

    def _request_clearance(self, drone: DroneState, t: float) -> None:
        if drone.goal is None:
            return
        self.comm_bus.send(
            CommMessage(
                sender_id=drone.drone_id,
                receiver_id="CONTROLLER",
                payload=ClearanceRequest(
                    drone_id=drone.drone_id,
                    origin=drone.position.copy(),
                    destination=drone.goal.copy(),
                    priority=DRONE_PROFILES.get(drone.profile_name, DRONE_PROFILES["COMMERCIAL_DELIVERY"]).priority,
                    timestamp_s=t,
                    profile_name=drone.profile_name,
                ),
                sent_time=t,
                channel="clearance_req",
            )
        )

    # ── APF 배치 루프 ─────────────────────────────────────────

    def _apf_batch_loop(self):
        """10 Hz: EVADING/RTL 드론에 대해 APF 힘 배치 계산"""
        dt = 0.1
        while True:
            yield self.env.timeout(dt)
            # Ablation: APF 계층 비활성 시 회피 힘을 계산하지 않음
            if self._ablate_apf:
                self.apf_forces = {}
                continue
            # L-3: RTL 드론도 APF 회피 대상에 포함
            evading = [
                d
                for d in self._drones.values()
                if d.flight_phase in (FlightPhase.EVADING, FlightPhase.RTL) and d.goal is not None
            ]
            if evading:
                states = [_drone_to_apf(d) for d in evading]
                goals = {d.drone_id: d.target for d in evading}

                # 각 드론 위치의 바람 속도 (강풍 조건 APF 파라미터 자동 선택용)
                t = float(self.env.now)
                wind_speeds = {d.drone_id: float(np.linalg.norm(self.wind_at(d.position, t))) for d in evading}

                # L-2 설계 결정: all_active에 TAKEOFF/LANDING 포함 (이웃 풀로 가시)
                # → 다른 드론이 이착륙 드론을 피하지만, 이착륙 드론 자체는 고정 수직 프로파일 유지
                all_active = [_drone_to_apf(d) for d in self._drones.values() if d.is_airborne]
                self.apf_forces = batch_compute_forces(
                    states, goals, [], comm_range=300.0, wind_speeds=wind_speeds, neighbor_states=all_active,
                    repulsion_scale=GRID_RESOLUTION**3,
                )
            else:
                self.apf_forces = {}

    # ── 분석 루프 ─────────────────────────────────────────────

    def _failure_injection_loop(self):
        """5초 주기: 확률 기반 고장/통신 두절 자동 주입"""
        INJECT_INTERVAL_S = 5.0
        start_s, end_s = self._failure_window
        while True:
            yield self.env.timeout(INJECT_INTERVAL_S)
            t = float(self.env.now)
            if not start_s <= t <= end_s:
                continue

            for drone in self._drones.values():
                if not drone.is_active or drone.flight_phase in (
                    FlightPhase.GROUNDED,
                    FlightPhase.FAILED,
                    FlightPhase.LANDING,
                ):
                    continue

                # 드론 고장 주입 (매 5초 간격 확률)
                if (
                    self._failure_rate > 0
                    and drone.failure_type == FailureType.NONE
                    and self.rng.random() < self._failure_rate * INJECT_INTERVAL_S / 60.0
                ):
                    failure = self._failure_types_pool[
                        self.rng.choice(len(self._failure_types_pool), p=self._failure_weights)
                    ]
                    if failure == FailureType.COMMS_LOSS:
                        drone.comms_status = CommsStatus.LOST
                    else:
                        drone.failure_type = failure
                    if failure == FailureType.MOTOR_FAILURE:
                        drone.flight_phase = FlightPhase.FAILED
                    elif failure == FailureType.BATTERY_CRITICAL:
                        drone.battery_pct = 3.0
                        drone.flight_phase = FlightPhase.LANDING
                    if self.analytics:
                        self.analytics.record_event(
                            "FAILURE_INJECTED",
                            t,
                            drone_id=drone.drone_id,
                            failure_type=failure.name,
                        )

                # 통신 두절 주입
                if (
                    self._comms_loss_rate > 0
                    and drone.comms_status == CommsStatus.NOMINAL
                    and self.rng.random() < self._comms_loss_rate * INJECT_INTERVAL_S / 60.0
                ):
                    drone.comms_status = CommsStatus.LOST
                    if self.analytics:
                        self.analytics.record_event(
                            "COMMS_LOSS_INJECTED",
                            t,
                            drone_id=drone.drone_id,
                        )

    def _comms_outage(self, drone: DroneState):
        """정해진 범위 안의 시각에 한 기체의 통신을 끊었다가 되살린다."""
        yield self.env.timeout(float(self.rng.uniform(*self._comms_outages["start_s"])))
        drone.comms_status = CommsStatus.LOST
        self.analytics.record_event("COMMS_LOSS_INJECTED", float(self.env.now), drone_id=drone.drone_id)
        yield self.env.timeout(float(self.rng.uniform(*self._comms_outages["duration_s"])))
        drone.comms_status = CommsStatus.NOMINAL

    def _analytics_loop(self):
        """1 Hz: 전체 드론 스냅샷 + 충돌 감지 (Spatial Hash 기반)"""
        sh = SpatialHash(cell_size=50.0)
        while True:
            yield self.env.timeout(1.0)
            t = float(self.env.now)
            self.analytics.record_snapshot(self._drones, t)

            # 컨트롤러에 현재 풍속 전달 → 동적 분리간격 조정
            if self.wind_models:
                cruise_level = np.array([0.0, 0.0, _DroneAgent.CRUISE_ALT])
                self.controller.update_wind_speed(float(np.linalg.norm(self.wind_at(cruise_level, t))))

            # Spatial Hash로 충돌 감지 (5 m 이내) — O(N·k)
            sh.clear()
            for did, d in self._drones.items():
                if d.is_airborne:
                    sh.insert(did, d.position)

            for id_a, id_b, dist in sh.query_pairs_with_dist(self._sep_lateral):
                da = self._drones[id_a]
                db = self._drones[id_b]
                if dist < 5.0:
                    self.analytics.record_event(
                        "COLLISION",
                        t,
                        drone_a=id_a,
                        drone_b=id_b,
                        dist_m=dist,
                        phase_a=da.flight_phase.name,
                        phase_b=db.flight_phase.name,
                        alt_a_m=float(da.position[2]),
                        alt_b_m=float(db.position[2]),
                    )
                elif dist < self._near_miss_m:
                    self.analytics.record_event("NEAR_MISS", t,
                                                drone_a=id_a, drone_b=id_b,
                                                dist_m=dist)
                elif abs(float(da.position[2] - db.position[2])) < self._sep_vertical:
                    self.analytics.record_event("CONFLICT", t,
                                                drone_a=id_a, drone_b=id_b,
                                                dist_m=dist)

    # ── 유틸리티 ─────────────────────────────────────────────

    @staticmethod
    def _deep_merge(base: dict, override: dict) -> None:
        for k, v in override.items():
            if k in base and isinstance(base[k], dict) and isinstance(v, dict):
                SwarmSimulator._deep_merge(base[k], v)
            else:
                base[k] = v


# ─────────────────────────────────────────────────────────────
# CLI 진입점
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="군집드론 시뮬레이터")
    parser.add_argument("--config", default="config/default_simulation.yaml")
    parser.add_argument("--duration", type=float, default=None, help="시뮬레이션 시간 (초)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--drones", type=int, default=None)
    args = parser.parse_args()

    override: dict = {}
    if args.drones is not None:
        override = {"drones": {"default_count": args.drones}}

    sim = SwarmSimulator(args.config, scenario_cfg=override or None, seed=args.seed)
    result = sim.run(args.duration)
    print(json.dumps(result.to_report_dict(), indent=2, ensure_ascii=False))
