"""
공역 컨트롤러 — SimPy 기반 1 Hz 제어 루프

책임:
  - ClearanceRequest 처리 (우선순위 큐 → A* 경로 → ClearanceResponse)
  - 충돌 예측 스캔 (KDTree → CPA → AdvisoryGenerator → ResolutionAdvisory)
  - 침입 드론 탐지 (is_registered=False → IntrusionAlert)
  - Voronoi 공역 분할 10 s 주기 갱신
  - 어드바이저리 만료 관리
"""

from __future__ import annotations

import heapq
import logging
import uuid
from functools import partial
from typing import TYPE_CHECKING

import numpy as np
import simpy
from scipy.spatial import KDTree

from simulation.cbs_planner.cbs import (
    GRID_RESOLUTION,
    cbs_plan,
    detect_conflict,
    position_to_grid,
)
from simulation.voronoi_airspace.voronoi_partition import compute_voronoi_partition
from src.airspace_control.agents.drone_profiles import DRONE_PROFILES
from src.airspace_control.agents.drone_state import DroneState, FlightPhase
from src.airspace_control.avoidance.resolution_advisory import AdvisoryGenerator
from src.airspace_control.comms.communication_bus import CommMessage, CommunicationBus
from src.airspace_control.comms.message_types import (
    ClearanceRequest,
    ClearanceResponse,
    IntrusionAlert,
    ResolutionAdvisory,
    TelemetryMessage,
)
from src.airspace_control.controller.priority_queue import FlightPriorityQueue
from src.airspace_control.planning.flight_path_planner import FlightPathPlanner
from src.airspace_control.utils.geo_math import distance_3d

if TYPE_CHECKING:
    from simulation.analytics import SimulationAnalytics

logger = logging.getLogger(__name__)


class AirspaceController:
    """
    공역 통제 컨트롤러.

    Parameters
    ----------
    env:            SimPy Environment
    comm_bus:       CommunicationBus 인스턴스
    planner:        FlightPathPlanner 인스턴스
    advisory_gen:   AdvisoryGenerator 인스턴스
    priority_queue: FlightPriorityQueue 인스턴스
    config:         default_simulation.yaml 설정 dict
    analytics:      SimulationAnalytics (선택)
    """

    CONTROL_HZ = 1.0  # 제어 루프 주파수
    # B2: Voronoi 갱신 10s 주기 — clearance 요청 시점에 최대 10s stale 가능.
    # 고속 드론(20 m/s) 기준 최대 200m 편차이나, Voronoi 셀 크기가 수 km이므로
    # 실제 충돌 위험은 극히 낮음. 성능상 10s 유지.
    VORONOI_INTERVAL_S = 10.0

    MIN_LOOKAHEAD_S = 30.0        # 접근 속도가 빨라도 최소한 이 시간만큼 앞을 본다
    MAX_EXTRAPOLATION_S = 2.0     # 이보다 오래 소식이 없으면 두절 절차대로 제자리에 있다고 본다
    ADVISORY_SETTLE_S = 6.0       # 권고가 효과를 낼 시간. 그 뒤에도 위험한 쌍은 다시 권고한다
    LOST_LINK_TIMEOUT_S = 10.0
    DEPARTURE_CLIMB_S = 25.0      # 순항 고도까지 오르는 약 17초에 여유를 더한 시간
    REROUTE = "reroute_nfz"       # 비행 중 경로 변경을 뜻하는 ClearanceResponse.reason
    MANOEUVRABLE = (FlightPhase.ENROUTE, FlightPhase.EVADING, FlightPhase.HOLDING)

    def __init__(
        self,
        env: simpy.Environment,
        comm_bus: CommunicationBus,
        planner: FlightPathPlanner,
        advisory_gen: AdvisoryGenerator,
        priority_queue: FlightPriorityQueue,
        config: dict,
        analytics: SimulationAnalytics | None = None,
    ) -> None:
        """인스턴스를 초기화한다."""
        self.env = env
        self.comm_bus = comm_bus
        self.planner = planner
        self.advisory_gen = advisory_gen
        self.pq = priority_queue
        self.config = config
        self.analytics = analytics

        self._active_drones: dict[str, DroneState] = {}
        self._active_routes: dict[str, list[np.ndarray]] = {}  # drone_id → 배정한 경유점
        self._pending: list[ClearanceRequest] = []
        self._advisories: dict[str, ResolutionAdvisory] = {}  # adv_id → adv
        self._intruders: set[str] = set()
        self._voronoi_cells: dict = {}
        self._lost_links: set[str] = set()
        self._holding_queue: list[tuple[float, str]] = []  # (entry_time, drone_id)
        self.MAX_HOLDING_QUEUE = 100  # HOLDING 큐 최대 크기

        # CBS vs A* 메트릭 추적
        self._cbs_attempts = 0
        self._cbs_successes = 0
        self._cbs_failures = 0
        self._astar_count = 0
        self._clearances_per_sec: float = 0.0
        self._clearance_count_window: list[float] = []  # 최근 처리 시각 리스트

        self._lat_min_base = float(config.get("separation_standards", {}).get("lateral_min_m", 50.0))
        self._lat_min = self._lat_min_base
        self._vert_min = float(config.get("separation_standards", {}).get("vertical_min_m", 15.0))
        self._near_lat = float(config.get("separation_standards", {}).get("near_miss_lateral_m", 10.0))
        self._lookahead = float(config.get("separation_standards", {}).get("conflict_lookahead_s", 90.0))
        self._max_clear = int(config.get("controller", {}).get("max_concurrent_clearances", 500))
        self._wind_speed: float = 0.0  # 현재 풍속 (m/s), 외부에서 갱신

        # CBS planner 파라미터 (config 기반, 적응형 타임아웃 지원)
        cbs_cfg = config.get("cbs_planner", {})
        self._cbs_max_ct_nodes = int(cbs_cfg.get("max_ct_nodes", 1000))
        self._cbs_max_astars = int(cbs_cfg.get("max_astars", 50))
        self._cbs_max_batch_size = int(cbs_cfg.get("max_batch_size", 6))
        self._cbs_adaptive = bool(cbs_cfg.get("adaptive_timeout", True))
        self._cbs_max_time = int(cbs_cfg.get("astar_max_time", 500))
        self._cbs_max_iterations = int(cbs_cfg.get("astar_max_iterations", 10000))

        lost_link = config.get("lost_link_protocol", {})
        self._loiter_s = float(lost_link.get("phase1_loiter_s", 30.0))
        self._rtl_alt_m = float(lost_link.get("phase2_rtl_altitude_m", 80.0))

        # Ablation 토글 (Phase 286): CBS 계층 비활성 시 per-drone A* 폴백만 사용.
        # 미설정 시 기존 동작과 완전 동일.
        self._disable_cbs = bool(config.get("ablation", {}).get("disable_cbs", False))
        # False면 경로를 미리 짜지 않고 목적지만 알려 준다. 금지구역과 다른 기체는 비행 중에 피한다.
        self._plan_routes = bool(config.get("controller", {}).get("plan_routes", True))

        # 텔레메트리/허가 요청 수신 구독
        comm_bus.subscribe("CONTROLLER", self._on_message)

    # ── SimPy 프로세스 ────────────────────────────────────────

    def run(self):
        """1 Hz 제어 루프 SimPy 프로세스"""
        dt = 1.0 / self.CONTROL_HZ
        while True:
            yield self.env.timeout(dt)
            t = float(self.env.now)
            self._update_dynamic_separation()
            self._process_clearances(t)
            self._manage_holding_queue(t)
            self._expire_advisories(t)
            self._scan_conflicts(t)
            self._detect_intruders(t)
            self._detect_lost_link(t)
            if int(round(t)) % int(self.VORONOI_INTERVAL_S) == 0:
                self._refresh_voronoi()

    def update_wind_speed(self, wind_speed: float) -> None:
        """외부에서 풍속 갱신 (시뮬레이터 → 컨트롤러)"""
        self._wind_speed = wind_speed

    def _update_dynamic_separation(self) -> None:
        """
        풍속 + 고밀도 기반 동적 분리간격 조정.

        - 풍속:
          - 0~5 m/s: 기본 분리간격 유지
          - 5~10 m/s: 선형 증가 (최대 1.4배)
          - 10~15 m/s: 선형 증가 (최대 1.6배)
          - >15 m/s: 1.6배 고정
        - 고밀도: 드론 수에 비례하여 분리간격 확대. 공역이 좁아 넓힐 자리가 없으면 그대로 둔다
        """
        # 풍속 기반 분리간격
        ws = self._wind_speed
        if ws <= 5.0:
            wind_factor = 1.0
        elif ws <= 10.0:
            wind_factor = 1.0 + 0.4 * (ws - 5.0) / 5.0
        elif ws <= 15.0:
            wind_factor = 1.4 + 0.2 * (ws - 10.0) / 5.0
        else:
            wind_factor = 1.6

        # 고밀도 기반 분리간격 (드론 수에 비례)
        active_count = len([d for d in self._active_drones.values() if d.is_active])
        if active_count > 150:
            density_factor = 1.5  # 150+ 드론 시 1.5배
        elif active_count > 100:
            density_factor = 1.3  # 100-150 드론 시 1.3배
        elif active_count > 50:
            density_factor = 1.1  # 50-100 드론 시 1.1배
        else:
            density_factor = 1.0

        # 넓힌 간격의 네 배(_scan_conflicts가 살피는 거리)보다 촘촘하면 넓힐 자리가 없다. 모두 계속 피하기만 한다
        spacing = 2.0 * self._half_side_m() / max(active_count, 1) ** 0.5
        if spacing < 4.0 * density_factor * self._lat_min_base:
            density_factor = 1.0

        # 최대값 사용
        self._lat_min = self._lat_min_base * max(wind_factor, density_factor)

    # ── HOLDING 큐 관리 ──────────────────────────────────────

    def _manage_holding_queue(self, t: float) -> None:
        """
        구조화된 HOLDING 큐 관리.

        - HOLDING 진입 드론을 큐에 등록
        - 선입선출(FIFO) 순서로 최대 3기씩 ENROUTE 복귀 허용
        - 최소 대기시간 5초 보장
        """
        max_release_per_tick = 3
        min_hold_s = 5.0

        # 새 HOLDING 드론 등록 (최대 큐 크기 제한)
        queued_ids = {did for _, did in self._holding_queue}
        for did, d in self._active_drones.items():
            if d.flight_phase == FlightPhase.HOLDING and did not in queued_ids:
                if len(self._holding_queue) < self.MAX_HOLDING_QUEUE:
                    heapq.heappush(self._holding_queue, (t, did))
                else:
                    # 큐 포화 → 즉시 RTL 전환 (안전)
                    d.flight_phase = FlightPhase.RTL
                    if self.analytics:
                        self.analytics.record_event(
                            "HOLDING_QUEUE_OVERFLOW",
                            t,
                            drone_id=did,
                            queue_size=len(self._holding_queue),
                        )

        # 더 이상 HOLDING이 아닌 드론 제거
        self._holding_queue = [
            (et, did)
            for et, did in self._holding_queue
            if did in self._active_drones and self._active_drones[did].flight_phase == FlightPhase.HOLDING
        ]
        heapq.heapify(self._holding_queue)

        # FIFO 해제: 최소 대기시간 경과한 드론부터
        released = 0
        while self._holding_queue and released < max_release_per_tick:
            entry_time, did = self._holding_queue[0]
            if t - entry_time < min_hold_s:
                break
            heapq.heappop(self._holding_queue)
            drone = self._active_drones.get(did)
            if drone and drone.flight_phase == FlightPhase.HOLDING:
                # ENROUTE 복귀 어드바이저리 발송
                adv = ResolutionAdvisory(
                    advisory_id=f"HQ-{uuid.uuid4().hex[:6].upper()}",
                    target_drone_id=did,
                    advisory_type="RESUME",
                    magnitude=0.0,
                    duration_s=0.0,
                    timestamp_s=t,
                    conflict_pair=None,
                )
                self.comm_bus.send(
                    CommMessage(
                        sender_id="CONTROLLER",
                        receiver_id=did,
                        payload=adv,
                        sent_time=t,
                        channel="advisory",
                    )
                )
                released += 1

    # ── 메시지 수신 ──────────────────────────────────────────

    def _on_message(self, msg: CommMessage) -> None:
        """CommBus 구독 콜백 — TelemetryMessage는 드론 상태 갱신, ClearanceRequest는 대기열에 추가"""
        payload = msg.payload
        if isinstance(payload, TelemetryMessage):
            self._update_drone_state(payload)
        elif isinstance(payload, ClearanceRequest):
            self._pending.append(payload)

    def _update_drone_state(self, tm: TelemetryMessage) -> None:
        """텔레메트리 메시지로 드론 상태 갱신 — 신규 드론은 자동 등록, 오래된 타임스탬프는 무시"""
        # Validate the complete sample before replacing any part of a good state.
        try:
            pos = np.asarray(tm.position, dtype=float)
            vel = np.asarray(tm.velocity, dtype=float)
            battery = float(tm.battery_pct)
            timestamp = float(tm.timestamp_s)
            phase = FlightPhase[tm.flight_phase]
        except (TypeError, ValueError, KeyError, OverflowError):
            return
        if (
            pos.shape != (3,) or vel.shape != (3,)
            or not np.isfinite(pos).all() or not np.isfinite(vel).all()
            or not np.isfinite(timestamp) or timestamp < 0 or not 0 <= battery <= 100
        ):
            return
        if not isinstance(tm.drone_id, str) or not tm.drone_id.strip():
            return
        profile = tm.profile_name if tm.is_registered else "ROGUE"
        if not isinstance(profile, str) or profile not in DRONE_PROFILES:
            return
        drone = self._active_drones.get(tm.drone_id)
        if drone is None:
            drone = DroneState(drone_id=tm.drone_id, position=pos.copy(), velocity=vel.copy())
            self._active_drones[tm.drone_id] = drone
        elif timestamp < drone.last_update_s:
            return
        else:
            drone.position = pos.copy()
            drone.velocity = vel.copy()
        drone.battery_pct = battery
        drone.profile_name = profile
        if drone.is_active and phase == FlightPhase.GROUNDED:  # 착륙
            self._active_routes.pop(tm.drone_id, None)
        drone.flight_phase = phase
        drone.last_update_s = timestamp

    def forget(self, drone_id: str) -> None:
        """시뮬레이션에서 제거된 드론을 관제 목록에서 지운다."""
        self._active_drones.pop(drone_id, None)
        self._active_routes.pop(drone_id, None)
        self._lost_links.discard(drone_id)

    # ── 허가 처리 ────────────────────────────────────────────

    @staticmethod
    def _valid_request(req: ClearanceRequest) -> bool:
        """Validate before heap comparison or coordinate conversion by either planner."""
        if not isinstance(req.drone_id, str) or not req.drone_id.strip():
            return False
        if isinstance(req.priority, bool) or not isinstance(req.priority, (int, np.integer)) or req.priority < 0:
            return False
        try:
            timestamp = float(req.timestamp_s)
            origin = np.asarray(req.origin, dtype=float)
            destination = np.asarray(req.destination, dtype=float)
        except (TypeError, ValueError, OverflowError):
            return False
        if not np.isfinite(timestamp) or timestamp < 0:
            return False
        if any(x.shape != (3,) or not np.isfinite(x).all() for x in (origin, destination)):
            return False
        req.timestamp_s, req.origin, req.destination = timestamp, origin, destination
        return True

    def _process_clearances(self, t: float) -> None:
        """대기 중 허가 요청을 처리 — 우선순위 큐에서 배치 추출 후 CBS 경로 계획 및 어드바이저리 발령"""
        # 대기 중 요청을 우선순위 큐에 삽입
        for req in self._pending:
            if not self._valid_request(req):
                if self.analytics:
                    self.analytics.record_event("CLEARANCE_INVALID", t)
                continue
            self.pq.push(req, req.timestamp_s)
        self._pending.clear()

        # 배치 수집: 최대 max_clear 건 꺼내기
        batch: list[ClearanceRequest] = []
        while len(batch) < self._max_clear:
            item = self.pq.pop()
            if item is None:
                break
            batch.append(item)

        # Keep the rolling window current even if this tick has no requests.
        window = self._clearance_count_window
        window[:] = [ts for ts in window if t - ts < 60.0]
        window.extend([t] * len(batch))
        self._clearances_per_sec = len(window) / 60.0
        if not batch:
            return

        # Reject occupied endpoints before spending time on route planning.
        # Process simultaneous requests in the existing priority order.
        decisions = []
        eligible: list[ClearanceRequest] = []
        for req in batch:
            reason, owner = self._clearance_blocker(req, t, eligible)
            decisions.append((req, reason, owner))
            if not reason:
                eligible.append(req)
        cbs_waypoints = self._eligible_batch_paths(eligible, t)

        for req, reason, voronoi_conflict in decisions:
            waypoints: list[np.ndarray] = []
            if not reason:
                waypoints = cbs_waypoints.get(req.drone_id, []) if self._plan_routes else [req.destination.copy()]
                if not waypoints:
                    self._astar_count += 1
                    waypoints = self._astar_waypoints(req.drone_id, req.origin, req.destination)
                if waypoints:
                    self._active_routes[req.drone_id] = waypoints
                else:
                    reason = "empty_route"
            approved = not reason
            resp = ClearanceResponse(
                drone_id=req.drone_id,
                approved=approved,
                assigned_waypoints=waypoints,
                altitude_band=(30.0, 120.0),
                timestamp_s=t,
                reason=reason,
                request_timestamp_s=req.timestamp_s,
            )
            self.comm_bus.send(
                CommMessage(
                    sender_id="CONTROLLER",
                    receiver_id=req.drone_id,
                    payload=resp,
                    sent_time=t,
                    channel="clearance",
                )
            )
            if not approved:
                self._active_routes.pop(req.drone_id, None)
            if self.analytics:
                event = "CLEARANCE_APPROVED" if approved else "CLEARANCE_DENIED"
                self.analytics.record_event(
                    event, t, drone_id=req.drone_id, voronoi_conflict=voronoi_conflict,
                    request_timestamp_s=req.timestamp_s, reason=reason,
                )

    def _astar_waypoints(self, drone_id: str, origin: np.ndarray, destination: np.ndarray) -> list[np.ndarray]:
        route = self.planner.plan_route(drone_id=drone_id, origin=origin, destination=destination)
        return [wp.position for wp in route.waypoints]

    def _clearance_blocker(
        self, req: ClearanceRequest, t: float, eligible: list[ClearanceRequest],
    ) -> tuple[str, str]:
        timeout = float(self.config.get("controller", {}).get("clearance_timeout_s", 300))
        if not req.timestamp_s <= t < req.timestamp_s + timeout:
            return "expired_request", ""
        for nfz in self.planner.nfz_list:
            dist = float(np.linalg.norm(req.destination[:2] - nfz["center"][:2]))
            if dist < nfz["radius_m"]:
                return f"destination_in_nfz:{dist:.0f}m", ""
        for point in (req.origin, req.destination):
            owner = self._check_voronoi_conflict(req.drone_id, point)
            if owner:
                return f"voronoi_conflict:{owner}", owner
        for other in eligible:
            if np.linalg.norm(req.origin[:2] - other.origin[:2]) < self._lat_min:
                return f"departure_occupied:{other.drone_id}", ""
        approaching = self._traffic_over(req.origin, req.drone_id)
        if approaching:
            return f"departure_traffic:{approaching}", ""
        return "", ""

    def _traffic_over(self, point: np.ndarray, drone_id: str) -> str:
        """이륙해 순항 고도에 오르는 동안 출발 지점 위로 들어올 기체를 찾는다."""
        for did, drone in self._active_drones.items():
            if did == drone_id or not drone.is_airborne:
                continue
            vel = drone.velocity[:2]
            rel = drone.position[:2] - point[:2]
            s = min(max(-float(rel @ vel) / max(float(vel @ vel), 1e-9), 0.0), self.DEPARTURE_CLIMB_S)
            if float(np.linalg.norm(rel + vel * s)) < self._lat_min:
                return did
        return ""

    def _eligible_batch_paths(self, batch: list[ClearanceRequest], t: float) -> dict[str, list]:
        if self._disable_cbs or not self._plan_routes or len(batch) < 3:
            return {}
        if len(batch) > self._cbs_max_batch_size:
            if self.analytics:
                self.analytics.record_event(
                    "CBS_SKIPPED_LARGE_BATCH", t, batch_size=len(batch),
                    max_batch_size=self._cbs_max_batch_size,
                )
            return {}
        self._cbs_attempts += 1
        paths = self._cbs_plan_batch(batch)
        if paths:
            self._cbs_successes += 1
        else:
            self._cbs_failures += 1
            if self.analytics:
                self.analytics.record_event("CBS_FALLBACK_ASTAR", t, batch_size=len(batch))
        return paths

    def _half_side_m(self) -> float:
        """Use the same centred square as the simulated airspace."""
        bounds = self.config.get("airspace", {}).get("bounds_km", {})
        return abs(float(bounds.get("x", [-5, 5])[1])) * 1000.0

    def _cbs_plan_batch(self, batch: list) -> dict[str, list]:
        """CBS로 동시 요청 배치의 충돌 없는 경로 세트 계산"""
        bounds_m = self._half_side_m()
        grid_bounds = {
            "x": [int(-bounds_m / GRID_RESOLUTION), int(bounds_m / GRID_RESOLUTION)],
            "y": [int(-bounds_m / GRID_RESOLUTION), int(bounds_m / GRID_RESOLUTION)],
            "z": [0, int(120.0 / GRID_RESOLUTION)],
        }
        starts = {}
        goals = {}
        for req in batch:
            starts[req.drone_id] = position_to_grid(req.origin)
            goals[req.drone_id] = position_to_grid(req.destination)

        # Keep CBS bounded: falling back to A* is preferable to spending
        # multiple wall-clock seconds in the constraint tree.
        ct_budget = self._cbs_max_ct_nodes
        if self._cbs_adaptive and len(batch) > 5:
            ct_budget = min(ct_budget * 2, 500)
        astar_budget = max(len(batch), min(self._cbs_max_astars, len(batch) * 3))

        try:
            paths = cbs_plan(starts, goals, grid_bounds,
                             max_ct_nodes=ct_budget,
                             max_astars=astar_budget,
                             max_time=self._cbs_max_time,
                             max_iterations=self._cbs_max_iterations,
                             passable=self.planner.passable,
                             stay_at_goal=False)
        except Exception:
            logger.warning("CBS planning failed for batch of %d drones", len(batch))
            return {}
        # 예산을 넘긴 미완성 결과는 쓰지 않고 드론별 A*로 넘긴다
        if any(paths.get(did, [None])[-1] != goal for did, goal in goals.items()) or detect_conflict(paths, False):
            return {}

        result: dict[str, list] = {}
        for did, grid_path in paths.items():
            # GridNode → 연속 좌표 변환 (10스텝마다, 금지구역을 끼고 도는 구간은 모든 칸)
            result[did] = [
                node.to_position() for i, node in enumerate(grid_path)
                if i % 10 == 0 or i == len(grid_path) - 1 or self.planner.beside_no_fly_zone(node)
            ]

        return result

    def _check_voronoi_conflict(self, drone_id: str, destination: np.ndarray) -> str:
        """Check actual endpoint occupancy, including between partition refreshes.

        The cells tile the entire map. Treating a distant owner's whole cell as
        occupied permanently denied every new applicant once three drones flew.
        A cell without a matching position remains conservatively reserved.
        """
        point = destination[:2]
        min_sq = self._lat_min**2
        for did, drone in self._active_drones.items():
            if did == drone_id or not drone.is_active:
                continue
            dx, dy = drone.position[:2] - point
            if dx * dx + dy * dy < min_sq:
                return did
        for did, cell in self._voronoi_cells.items():
            if did == drone_id or did in self._active_drones:
                continue
            vertices = getattr(cell, "vertices", None)
            if vertices is not None and len(vertices) >= 3 and _point_in_polygon(point, vertices):
                return did
        return ""

    # ── 충돌 스캔 ────────────────────────────────────────────

    def _scan_conflicts(self, t: float) -> None:
        """CPA 기반 충돌 예측 — 예측 시간 안에 만날 수 있는 쌍을 모두 보고 급한 순서로 권고를 보낸다."""
        drones = [d for d in self._active_drones.values() if d.is_airborne]
        if len(drones) < 2:
            return

        # 텔레메트리 지연 보정: 마지막 수신 이후 이동한 만큼 외삽
        lag = np.array([t - d.last_update_s if d.last_update_s > 0 else 0.0 for d in drones]).clip(min=0.0)
        vel = np.array([d.velocity for d in drones], dtype=float)
        vel[lag > self.MAX_EXTRAPOLATION_S] = 0.0
        pos = np.array([d.position for d in drones], dtype=float) + vel * lag[:, None]

        # 탐지 반경 = 분리 기준 + 접근 속도 × 예측 시간 (느린 접근은 아래 lookahead가 분리 기준 3배 거리까지 본다)
        top_speed = float(np.linalg.norm(vel, axis=1).max())
        reach = self._lat_min + max(3.0 * self._lat_min, 2.0 * top_speed * self.MIN_LOOKAHEAD_S)
        pairs = KDTree(pos).query_pairs(reach, output_type="ndarray")
        if not len(pairs):
            return

        rel_pos = pos[pairs[:, 0]] - pos[pairs[:, 1]]
        rel_vel = vel[pairs[:, 0]] - vel[pairs[:, 1]]
        closing = np.linalg.norm(rel_vel, axis=1)
        lookahead = np.maximum(
            self.MIN_LOOKAHEAD_S, np.minimum(self._lookahead, 3.0 * self._lat_min / np.maximum(closing, 0.5))
        )
        cpa_t = np.clip(-(rel_pos * rel_vel).sum(axis=1) / np.maximum(closing**2, 1e-10), 0.0, lookahead)
        gap = rel_pos + rel_vel * cpa_t[:, None]
        cpa_dist = np.linalg.norm(gap, axis=1)
        risky = np.flatnonzero(
            (cpa_dist < self._lat_min) & (np.abs(gap[:, 2]) < self._vert_min) & (cpa_t < lookahead)
        )

        # 뒤에 온 권고가 다른 기동을 시켰다면 앞선 권고는 더 이상 지켜지지 않으므로 그 쌍을 다시 살핀다
        current = {adv.target_drone_id: adv.advisory_type for adv in self._advisories.values()}
        covered = {
            frozenset((adv.target_drone_id, adv.conflict_pair))
            for adv in self._advisories.values()
            if adv.conflict_pair and t - adv.timestamp_s < self.ADVISORY_SETTLE_S
            and adv.advisory_type == current[adv.target_drone_id]
        }
        ordered: set[str] = set()  # 이번 주기에 이미 권고를 받은 드론
        room = np.full(len(drones), np.inf)  # 이번 주기 권고대로 바꿀 고도 폭. 그만큼 움직이면 수평을 잡는다
        for k in risky[np.argsort(cpa_t[risky], kind="stable")]:
            i, j = pairs[k]
            da, db = drones[i], drones[j]
            if frozenset((da.drone_id, db.drone_id)) in covered:
                continue
            if self.analytics:
                self.analytics.record_event(
                    "CONFLICT", t, drone_a=da.drone_id, drone_b=db.drone_id,
                    cpa_dist_m=float(cpa_dist[k]), cpa_t_s=float(cpa_t[k]),
                )
            # 이번 주기에 상대가 고도를 바꾸기로 해서 이미 벌어지는 쌍은 그대로 둔다
            if {da.drone_id, db.drone_id} & ordered and (
                abs(np.diff(self._altitudes_at(pos[[i, j]], vel[[i, j]], room[[i, j]], cpa_t[k]))[0]) >= self._vert_min
            ):
                continue
            # 권고를 따를 수 있는 드론(순항·회피·대기 중이고 통신이 살아 있는 등록 기체) 중 우선순위가 낮은 쪽이 피한다
            able = [
                d for d, stale in ((da, lag[i]), (db, lag[j]))
                if d.flight_phase in self.MANOEUVRABLE and d.profile_name != "ROGUE"
                and stale <= self.MAX_EXTRAPOLATION_S and d.drone_id not in ordered
            ]
            if not able:
                continue
            target = able[0] if len(able) == 1 else self._pick_target(da, db)
            threat = db if target is da else da
            adv = self.advisory_gen.generate(
                target, threat, float(cpa_dist[k]), float(cpa_t[k]), t,
                level_free=partial(self._level_is_free, (i, j) if target is da else (j, i), pos, vel, room),
            )
            ordered.add(target.drone_id)
            if adv.advisory_type in (AdvisoryGenerator.CLIMB, AdvisoryGenerator.DESCEND):
                climb = DRONE_PROFILES.get(target.profile_name, DRONE_PROFILES["COMMERCIAL_DELIVERY"]).climb_rate_ms
                idx = i if target is da else j
                vel[idx, 2] = climb if adv.advisory_type == AdvisoryGenerator.CLIMB else -climb
                room[idx] = adv.magnitude
            self._send_advisory(adv)
            if self.analytics:
                self.analytics.record_event(
                    "ADVISORY_ISSUED", t, advisory_id=adv.advisory_id, target=target.drone_id,
                    advisory_type=adv.advisory_type,
                )

    @staticmethod
    def _altitudes_at(pos: np.ndarray, vel: np.ndarray, room: np.ndarray, seconds: float | np.ndarray) -> np.ndarray:
        return pos[:, 2] + np.clip(vel[:, 2] * seconds, -room, room)

    def _level_is_free(
        self, pair: tuple[int, int], pos: np.ndarray, vel: np.ndarray, room: np.ndarray, altitude: float
    ) -> bool:
        """pair[0]이 altitude로 옮겨도 상대(pair[1]) 말고 다른 기체와 가까워지지 않는지 확인한다."""
        rel_pos, rel_vel = pos[:, :2] - pos[pair[0], :2], vel[:, :2] - vel[pair[0], :2]
        s = np.clip(
            -(rel_pos * rel_vel).sum(axis=1) / np.maximum((rel_vel**2).sum(axis=1), 1e-9), 0.0, self.MIN_LOOKAHEAD_S
        )
        close = np.linalg.norm(rel_pos + rel_vel * s[:, None], axis=1) < self._lat_min
        close[list(pair)] = False
        return not bool((close & (np.abs(self._altitudes_at(pos, vel, room, s) - altitude) < self._vert_min)).any())

    def _send_advisory(self, adv: ResolutionAdvisory) -> None:
        self._advisories[adv.advisory_id] = adv
        self.comm_bus.send(
            CommMessage(
                sender_id="CONTROLLER",
                receiver_id=adv.target_drone_id,
                payload=adv,
                sent_time=float(self.env.now),
                channel="advisory",
            )
        )

    def _pick_target(self, da: DroneState, db: DroneState) -> DroneState:
        """어드바이저리를 받을 드론 선택 (낮은 우선순위, 동률 시 ID 기반 타이브레이크)"""
        pri_a = DRONE_PROFILES.get(da.profile_name, DRONE_PROFILES["COMMERCIAL_DELIVERY"]).priority
        pri_b = DRONE_PROFILES.get(db.profile_name, DRONE_PROFILES["COMMERCIAL_DELIVERY"]).priority
        if pri_a != pri_b:
            return da if pri_a > pri_b else db
        # 동일 우선순위: ID가 큰 드론이 회피 (공정한 결정론적 타이브레이크)
        return da if da.drone_id > db.drone_id else db

    # ── Lost-Link 탐지 ───────────────────────────────────────

    def _detect_lost_link(self, t: float) -> None:
        """텔레메트리 타임아웃으로 Lost-Link 감지 → 3-phase RA 시퀀스 발령 (두절 한 번에 한 번)

        기체는 두절되면 같은 절차를 스스로 수행한다. 이 시퀀스는 송신만 막힌 기체를 위한 일방 송신이다.
        """
        for did, drone in self._active_drones.items():
            stale = t - drone.last_update_s
            if not drone.is_active or stale <= self.LOST_LINK_TIMEOUT_S:
                self._lost_links.discard(did)
                continue
            if did in self._lost_links:
                continue
            self._lost_links.add(did)
            for adv in self.advisory_gen.generate_lost_link_sequence(drone, self._loiter_s, self._rtl_alt_m, now=t):
                self._send_advisory(adv)
            if self.analytics:
                self.analytics.record_event("LOST_LINK_DETECTED", t, drone_id=did, stale_s=stale)

    # ── 침입 탐지 ────────────────────────────────────────────

    def _detect_intruders(self, t: float) -> None:
        """ROGUE 프로파일 드론 탐지 후 IntrusionAlert 브로드캐스트 (중복 발령 방지)"""
        for did, drone in self._active_drones.items():
            if did in self._intruders:
                continue
            if getattr(drone, "profile_name", "") == "ROGUE" and drone.is_active:
                threat = self._threat_level(drone)
                alert = IntrusionAlert(
                    alert_id=f"ALT-{uuid.uuid4().hex[:6].upper()}",
                    intruder_id=did,
                    detection_position=drone.position.copy(),
                    detection_time_s=t,
                    threat_level=threat,
                )
                self.comm_bus.send(
                    CommMessage(
                        sender_id="CONTROLLER",
                        receiver_id="BROADCAST",
                        payload=alert,
                        sent_time=t,
                        channel="alert",
                    )
                )
                self._intruders.add(did)
                if self.analytics:
                    self.analytics.record_event("INTRUSION_DETECTED", t, intruder_id=did, threat_level=threat)

    def _threat_level(self, intruder: DroneState) -> str:
        """침입자와 가장 가까운 등록 드론까지의 거리로 위협 레벨 분류 (CRITICAL/HIGH/MEDIUM/LOW)"""
        min_dist = min(
            (
                distance_3d(intruder.position, d.position)
                for d in self._active_drones.values()
                if d.drone_id != intruder.drone_id and d.is_active
            ),
            default=9999.0,
        )
        if min_dist < 100.0:
            return "CRITICAL"
        if min_dist < 300.0:
            return "HIGH"
        if min_dist < 1000.0:
            return "MEDIUM"
        return "LOW"

    # ── 어드바이저리 만료 ─────────────────────────────────────

    def _expire_advisories(self, t: float) -> None:
        """duration_s를 초과한 어드바이저리를 만료 처리하여 _advisories 딕셔너리에서 제거"""
        expired = [aid for aid, adv in self._advisories.items() if t >= adv.timestamp_s + adv.duration_s]
        for aid in expired:
            del self._advisories[aid]

    # ── Voronoi 갱신 & 밀도 기반 제어 ────────────────────────

    def _refresh_voronoi(self) -> None:
        """활성 드론 위치 기반 Voronoi 공역 분할 갱신 — 드론 3대 이상일 때만 실행"""
        positions = {did: d.position.copy() for did, d in self._active_drones.items() if d.is_active}
        if len(positions) < 3:
            self._voronoi_cells = {}
            return
        bounds_m = self._half_side_m()
        bounds_dict = {
            "x": [-bounds_m, bounds_m],
            "y": [-bounds_m, bounds_m],
        }
        try:
            self._voronoi_cells = compute_voronoi_partition(positions, bounds_dict)
            self._apply_density_based_separation()
        except Exception as exc:
            # 2차 점검 #4: 예외 시 stale Voronoi 셀을 다음 갱신(10s)까지 그대로 사용하면
            # 드론 위치가 크게 바뀐 뒤 clearance 판정이 부정확해진다. 명시 클리어.
            logger.warning("Voronoi partition failed with %d drones: %s", len(positions), exc)
            self._voronoi_cells = {}

    def _apply_density_based_separation(self) -> None:
        """
        Voronoi 셀 면적 기반 밀도 관리.

        - 고밀도 셀(면적 < 2 km²) 드론: 분리간격 추가 확대 + 고도 밴드 할당
        - 밀도 정보를 _density_scores에 저장하여 허가 우선순위에 활용
        """
        if not self._voronoi_cells:
            return

        high_density_threshold_km2 = 2.0
        self._density_scores: dict[str, float] = {}

        for did, cell in self._voronoi_cells.items():
            if cell.area_km2 <= 0:
                continue
            drone = self._active_drones.get(did)
            if drone is None or not drone.is_active:
                continue

            # 밀도 점수: 면적이 작을수록 높음 (0.0~1.0)
            density = max(0.0, min(1.0, 1.0 - cell.area_km2 / 10.0))
            self._density_scores[did] = density

            if drone.flight_phase not in (FlightPhase.ENROUTE,):
                continue

            # 고밀도 셀 드론: 고도 밴드 + 분리 확대
            if cell.area_km2 < high_density_threshold_km2:
                drone._voronoi_alt_band = cell.altitude_band

    def _get_density_priority_boost(self, drone_id: str) -> float:
        """고밀도 지역 드론의 허가 우선순위 부스트 (0.0~0.5)"""
        return getattr(self, "_density_scores", {}).get(drone_id, 0.0) * 0.5

    # ── 동적 NFZ 관리 ──────────────────────────────────────────

    def add_dynamic_nfz(
        self,
        nfz_id: str,
        center: np.ndarray,
        radius_m: float,
        t: float,
    ) -> int:
        """
        런타임 중 비행금지구역 추가 → 구역에 있거나 지나갈 드론의 경로 변경.

        목적지가 새 구역 안이거나 배정한 경로를 모르는 드론은 귀환시킨다.

        Returns
        -------
        int : 재경로 지시를 받은 드론 수
        """
        zone = np.array(center, dtype=float)
        self.planner.nfz_list.append({"center": zone, "radius_m": float(radius_m), "id": nfz_id})
        logger.info("동적 NFZ 추가: %s (%.0fm 반경, center=%s)", nfz_id, radius_m, center[:2])

        if self.analytics:
            self.analytics.record_event("NFZ_ADDED", t, nfz_id=nfz_id, radius_m=radius_m)

        rerouted = 0
        for did, drone in self._active_drones.items():
            if not drone.is_active:
                continue
            route = self._active_routes.get(did, [])
            if _distance_to_path(zone, [drone.position, *route]) >= radius_m * 1.2:  # 반경 + 20% 여유
                continue
            rerouted += 1
            if not route or self.planner.in_no_fly_zone(route[-1]):
                self._send_advisory(ResolutionAdvisory(
                    advisory_id=f"NFZ-{uuid.uuid4().hex[:6].upper()}",
                    target_drone_id=did,
                    advisory_type="RTL",
                    magnitude=0.0,
                    duration_s=30.0,
                    timestamp_s=t,
                    conflict_pair=None,
                ))
                continue
            waypoints = self._astar_waypoints(did, drone.position, route[-1])
            self._active_routes[did] = waypoints
            self.comm_bus.send(CommMessage(
                sender_id="CONTROLLER",
                receiver_id=did,
                payload=ClearanceResponse(
                    drone_id=did, approved=True, assigned_waypoints=waypoints,
                    altitude_band=(30.0, 120.0), timestamp_s=t, reason=self.REROUTE,
                ),
                sent_time=t,
                channel="clearance",
            ))
        return rerouted

    def remove_dynamic_nfz(self, nfz_id: str, t: float) -> bool:
        """런타임 중 비행금지구역 해제"""
        before = len(self.planner.nfz_list)
        self.planner.nfz_list = [n for n in self.planner.nfz_list if n.get("id") != nfz_id]
        removed = len(self.planner.nfz_list) < before
        if removed:
            logger.info("동적 NFZ 해제: %s", nfz_id)
            if self.analytics:
                self.analytics.record_event("NFZ_REMOVED", t, nfz_id=nfz_id)
        return removed


# ── 모듈 수준 유틸리티 ─────────────────────────────────────────


def _distance_to_path(point: np.ndarray, path: list) -> float:
    """수평면에서 한 점과 꺾은선 사이의 최단 거리."""
    p = np.asarray(path, dtype=float)[:, :2]
    start, step = p[:-1], np.diff(p, axis=0)
    if not len(step):
        return float(np.linalg.norm(p[0] - point[:2]))
    s = np.clip(((point[:2] - start) * step).sum(axis=1) / np.maximum((step**2).sum(axis=1), 1e-9), 0.0, 1.0)
    return float(np.linalg.norm(start + step * s[:, None] - point[:2], axis=1).min())


def _point_in_polygon(point: np.ndarray, vertices) -> bool:
    """
    2D Ray-casting 알고리즘으로 점이 다각형 내부에 있는지 판정.

    Parameters
    ----------
    point:    [x, y] ndarray
    vertices: iterable of [x, y] (polygon vertices in order)
    """
    px, py = float(point[0]), float(point[1])
    verts = [(float(v[0]), float(v[1])) for v in vertices]
    n = len(verts)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = verts[i]
        xj, yj = verts[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside
