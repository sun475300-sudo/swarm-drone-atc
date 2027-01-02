"""드론 에이전트 (SimPy 10 Hz 프로세스).

SDACS Layer 1 — 드론 1기의 물리/상태 머신 처리.

이 모듈은 simulation/simulator.py의 _DroneAgent 클래스를 분리한 것이다.
SwarmSimulator(Layer 3)에서 import하여 사용한다.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np
import simpy

from simulation.apf_engine.apf import APFState
from src.airspace_control.agents.drone_profiles import DRONE_PROFILES
from src.airspace_control.agents.drone_state import (
    CommsStatus,
    DroneState,
    FailureType,
    FlightPhase,
)
from src.airspace_control.avoidance.resolution_advisory import AdvisoryGenerator
from src.airspace_control.comms.communication_bus import CommMessage
from src.airspace_control.comms.message_types import (
    ClearanceResponse,
    ResolutionAdvisory,
    TelemetryMessage,
)

if TYPE_CHECKING:
    from simulation.simulator import SwarmSimulator

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# 공유 유틸리티
# ─────────────────────────────────────────────────────────────


def _drone_to_apf(d: DroneState) -> APFState:
    """DroneState를 APF 계산용 APFState로 변환 (position·velocity 복사)"""
    return APFState(
        position=d.position.copy(),
        velocity=d.velocity.copy(),
        drone_id=d.drone_id,
    )


def _estimate_power_w(
    speed_ms: float,
    profile,
    altitude_m: float = 60.0,
    headwind_ms: float = 0.0,
    climb_rate_ms: float = 0.0,
) -> float:
    """정밀 동력 모델 (W)

    - 호버 기본 소모 (배터리 용량 / 체공 시간)
    - 공기 저항: 속도² 비례
    - 고도 보정: 공기 밀도 저하 → 효율 감소 (1% / 100m)
    - 역풍 보정: 실효 속도 증가분만큼 추가 소모
    - 상승/하강: 상승 시 추가 에너지, 하강 시 미세 회수
    """
    endurance_s = profile.endurance_min * 60.0
    p_hover = profile.battery_wh * 3600.0 / endurance_s if endurance_s > 0 else 0.0

    effective_speed = max(0.0, speed_ms + headwind_ms * 0.5)
    p_drag = 0.5 * effective_speed**2

    alt_factor = 1.0 + altitude_m * 0.00012

    p_climb = climb_rate_ms * 25.0 if climb_rate_ms > 0 else climb_rate_ms * 5.0

    return max(0.0, (p_hover + p_drag) * alt_factor + p_climb)


def _clamp_speed(vel: np.ndarray, max_spd: float, wind_speed: float = 0.0) -> np.ndarray:
    """속도 클램핑 (강풍 조건에서 비상 속도 모드 활성화).

    강풍(>10 m/s) 시 바람 속도보다 최소 5 m/s 빠르게 비행할 수 있도록 보장.
    """
    effective_max_spd = max(max_spd, wind_speed + 5.0) if wind_speed > 10.0 else max_spd
    spd = float(np.linalg.norm(vel))
    if spd > effective_max_spd:
        return vel / spd * effective_max_spd
    return vel


# ─────────────────────────────────────────────────────────────
# 드론 에이전트 (SimPy 프로세스)
# ─────────────────────────────────────────────────────────────


class DroneAgent:
    """드론 1기를 담당하는 SimPy 프로세스 래퍼 (Layer 1, 10 Hz).

    ``sim``은 ``SwarmSimulator`` 인스턴스를 받는다. 순환 import를 피하기 위해
    타입 힌트에만 TYPE_CHECKING 가드를 사용하고, 런타임에는 duck-typing으로 접근한다.
    """

    CRUISE_ALT = 60.0
    TAKEOFF_RATE = 3.5
    LAND_RATE = 2.5
    FAIL_RATE = 1.5
    WAYPOINT_TOL = 80.0
    LANDING_TOL = 3.0  # 배정받은 자리 위에서 하강을 시작하는 거리
    APPROACH_GAIN = 0.4  # 접근 속도(m/s) = 남은 거리(m) × 이 값, 순항 속도까지
    BATTERY_TICK_INTERVAL = 5
    BATTERY_CRITICAL_PCT = 5.0
    TELEMETRY_INTERVAL = 5
    EMERGENCY_WIND_SPEED = 10.0
    HOLD_S = 5.0

    def __init__(
        self,
        env: simpy.Environment,
        drone: DroneState,
        sim: SwarmSimulator,
        dt: float,
        not_before_s: float = 0.0,
    ) -> None:
        """인스턴스를 초기화한다."""
        self.env = env
        self.drone = drone
        self.sim = sim
        self.dt = dt
        self._pending_since: float | None = None
        self._retry_after = not_before_s
        self._clearance_timeout = float(sim.cfg.get("controller", {}).get("clearance_timeout_s", 300))
        if not np.isfinite(self._clearance_timeout) or self._clearance_timeout <= 0:
            raise ValueError("clearance_timeout_s must be finite and positive")
        limits = sim.cfg.get("drones", {})
        self._min_alt = float(limits.get("min_altitude_m", 30.0))
        self._max_alt = float(limits.get("max_altitude_m", 120.0))
        lost_link = sim.cfg.get("lost_link_protocol", {})
        self._loiter_s = float(lost_link.get("phase1_loiter_s", 30.0))
        self._rtl_alt = float(lost_link.get("phase2_rtl_altitude_m", 80.0))

        self._wind = np.zeros(3)
        self._air_velocity = drone.velocity.copy()  # 바람을 뺀 속도
        self._maneuver = AdvisoryGenerator.EVADE_APF
        self._evade_alt = self.CRUISE_ALT
        self._turn_rad = 0.0
        self._home: np.ndarray | None = None  # 귀환할 착륙 자리

        sim.comm_bus.subscribe(drone.drone_id, self._on_message)

    def _on_message(self, msg: CommMessage) -> None:
        """CommBus 구독 콜백 — ResolutionAdvisory·ClearanceGrant·IntrusionAlert 처리"""
        payload = msg.payload
        drone = self.drone
        if drone.comms_status == CommsStatus.LOST:
            return

        if isinstance(payload, ResolutionAdvisory):
            now = float(self.env.now)
            # 어드바이저리 종단 전달 지연(컨트롤러 발신→드론 수신) 기록.
            if self.sim.analytics is not None:
                self.sim.analytics.record_advisory_latency(max(0.0, now - float(msg.sent_time)))
            # 아직 시작 시각이 되지 않았거나 이미 끝난 권고는 따르지 않는다
            if not payload.timestamp_s <= now < payload.timestamp_s + payload.duration_s:
                return
            if drone.flight_phase not in (FlightPhase.ENROUTE, FlightPhase.HOLDING, FlightPhase.EVADING):
                return
            if payload.advisory_type in AdvisoryGenerator.EVASION_TYPES:
                self._begin_evasion(payload)
            elif payload.advisory_type == AdvisoryGenerator.HOLD:
                drone.flight_phase = FlightPhase.HOLDING
                drone.hold_start_s = None
                drone.evade_end_s = None
            elif payload.advisory_type == AdvisoryGenerator.RTL:
                drone.flight_phase = FlightPhase.RTL

        elif isinstance(payload, ClearanceResponse):
            if msg.sender_id == "CONTROLLER" and msg.channel == "clearance" and payload.drone_id == drone.drone_id:
                self._handle_clearance(payload)

    def _begin_evasion(self, advisory: ResolutionAdvisory) -> None:
        """권고 종류와 크기를 기체의 목표 고도와 방향으로 바꾼다."""
        drone = self.drone
        kind, magnitude = advisory.advisory_type, float(advisory.magnitude)
        climb = {AdvisoryGenerator.CLIMB: magnitude, AdvisoryGenerator.DESCEND: -magnitude}.get(kind, 0.0)
        # 다른 기체 때문에 선회하더라도 진행 중이던 고도 변경은 마친다
        if climb or drone.flight_phase != FlightPhase.EVADING:
            self._evade_alt = float(np.clip(drone.position[2] + climb, self._min_alt, self._max_alt))
        drone.flight_phase = FlightPhase.EVADING
        drone.evade_end_s = max(drone.evade_end_s or 0.0, advisory.timestamp_s + advisory.duration_s)
        self._maneuver = kind
        # 방위각은 x축에서 y축 쪽으로 커진다 (x 북, y 동 기준 시계 방향 = 우선회)
        turn = {AdvisoryGenerator.TURN_RIGHT: magnitude, AdvisoryGenerator.TURN_LEFT: -magnitude}.get(kind, 0.0)
        self._turn_rad = float(np.radians(turn))

    def _can_depart(self) -> bool:
        d = self.drone
        return (
            d.flight_phase == FlightPhase.GROUNDED and d.goal is not None
            and d.battery_pct > 20.0 and not d.is_failed and d.comms_status != CommsStatus.LOST
        )

    def _handle_clearance(self, response: ClearanceResponse) -> None:
        """A simulated departure requires a timely approval for the exact pending request."""
        d = self.drone
        now = float(self.env.now)
        requested = self._pending_since
        if not isinstance(response.approved, bool):
            return
        try:
            issued = float(response.timestamp_s)
        except (TypeError, ValueError, OverflowError):
            return
        if not 0 <= issued <= now:
            return
        reroute = response.reason == self.sim.controller.REROUTE
        if reroute:
            if d.flight_phase not in (
                FlightPhase.TAKEOFF, FlightPhase.ENROUTE, FlightPhase.EVADING, FlightPhase.HOLDING,
            ):
                return
        else:
            if requested is None or response.request_timestamp_s != requested:
                return
            if not (requested <= issued and now < requested + self._clearance_timeout):
                return
            if not response.approved:
                self._pending_since = None
                # A rejected destination can be reconsidered after the partition refresh.
                self._retry_after = now + self.sim.controller.VORONOI_INTERVAL_S
                return
            if not self._can_depart():
                return
        if not response.approved:
            return
        try:
            points = np.asarray(response.assigned_waypoints, dtype=float)
        except (TypeError, ValueError, OverflowError):
            return
        if points.ndim != 2 or points.shape[1] != 3 or not len(points) or not np.isfinite(points).all():
            return
        d.waypoints = [wp.copy() for wp in points]
        d.current_waypoint_idx = 0
        if not reroute:
            self._pending_since = None
            d.flight_phase = FlightPhase.TAKEOFF
            self.sim.analytics.record_event(
                "DEPARTURE", now, drone_id=d.drone_id, request_timestamp_s=requested,
            )

    def run(self):
        """메인 실행 루프를 수행한다."""
        drone = self.drone
        sim = self.sim
        dt = self.dt
        profile = DRONE_PROFILES.get(drone.profile_name, DRONE_PROFILES["COMMERCIAL_DELIVERY"])

        while True:
            yield self.env.timeout(dt)
            t = float(self.env.now)
            if sim._drones.get(drone.drone_id) is not drone:
                # 제거된 드론. 보내 둔 텔레메트리가 도착할 시간이 지났으므로 관제 목록에서도 지운다
                sim.comm_bus.unsubscribe(drone.drone_id, self._on_message)
                sim.controller.forget(drone.drone_id)
                return
            wind = sim.wind_at(drone.position, t)
            wind_speed = float(np.linalg.norm(wind))

            # 1. 배터리 (2Hz: 매 5틱마다 계산)
            tick_count = int(round(t / dt))
            if tick_count % 5 == 0 and drone.flight_phase not in (FlightPhase.GROUNDED, FlightPhase.FAILED):
                dt_bat = dt * 5
                alt = float(drone.position[2]) if len(drone.position) > 2 else 60.0
                climb_rate = float(drone.velocity[2]) if len(drone.velocity) > 2 else 0.0
                headwind = -float(np.dot(wind, drone.velocity / drone.speed)) if drone.speed > 0.1 else 0.0
                pw = _estimate_power_w(
                    drone.speed,
                    profile,
                    altitude_m=alt,
                    headwind_ms=headwind,
                    climb_rate_ms=climb_rate,
                )
                draw_wh = min(pw * dt_bat / 3600.0, drone.battery_pct * profile.battery_wh / 100)
                sim.analytics.record_energy_use(drone.drone_id, draw_wh)
                drone.battery_pct -= draw_wh / profile.battery_wh * 100.0
                drone.battery_pct = max(0.0, drone.battery_pct)
                if drone.battery_pct < 5.0 and drone.failure_type == FailureType.NONE:
                    drone.failure_type = FailureType.BATTERY_CRITICAL
                    drone.flight_phase = FlightPhase.LANDING

            # 2. 통신 상태 → Lost-link 처리
            self._handle_comms(drone, t, profile)

            # 3. 고장 처리
            self._handle_failure(drone, t)

            # 4. APF (EVADING/RTL 모드)
            if drone.flight_phase in (FlightPhase.EVADING, FlightPhase.RTL):
                force = sim.apf_forces.get(drone.drone_id, np.zeros(3))
            else:
                force = np.zeros(3)

            # 5. 비행 단계 상태 머신 — 공기에 대한 속도를 정한다
            prev_position = drone.position.copy()
            phase_before = drone.flight_phase
            self._wind = wind
            self._state_machine(drone, dt, profile, force, t, sim)
            self._air_velocity = drone.velocity.copy()

            # 6. 위치 적분 — 바람은 여기서 한 번만 더한다. 대기 중인 기체는 바람을 버티고 제자리를 지킨다
            if drone.flight_phase not in (
                FlightPhase.GROUNDED,
                FlightPhase.FAILED,
                FlightPhase.TAKEOFF,
                FlightPhase.LANDING,
            ):
                if drone.flight_phase != FlightPhase.HOLDING:
                    drone.velocity[:2] += wind[:2]
                if drone.profile_name != "ROGUE":  # 침입 기체는 금지구역을 지키지 않는다
                    drone.velocity = sim.planner.keep_out(
                        drone.position, drone.velocity,
                        go_around=drone.flight_phase in (FlightPhase.ENROUTE, FlightPhase.RTL),
                    )
                if drone.flight_phase == FlightPhase.EVADING and wind_speed > 10.0:
                    drone.velocity = _clamp_speed(drone.velocity, profile.max_speed_ms, wind_speed)
                else:
                    drone.velocity = _clamp_speed(drone.velocity, profile.max_speed_ms)
                drone.position += drone.velocity * dt
                drone.position[0] = float(np.clip(drone.position[0], -sim.bounds_m, sim.bounds_m))
                drone.position[1] = float(np.clip(drone.position[1], -sim.bounds_m, sim.bounds_m))
                drone.position[2] = float(np.clip(drone.position[2], 0.0, 120.0))
                geofence_margin = sim.bounds_m * 0.9
                if (
                    abs(drone.position[0]) > geofence_margin
                    or abs(drone.position[1]) > geofence_margin
                ) and drone.flight_phase in (FlightPhase.ENROUTE, FlightPhase.EVADING):
                    drone.flight_phase = FlightPhase.RTL

            if phase_before not in (FlightPhase.GROUNDED, FlightPhase.FAILED) or drone.flight_phase not in (
                FlightPhase.GROUNDED,
                FlightPhase.FAILED,
            ):
                drone.distance_flown_m += float(np.linalg.norm(drone.position - prev_position))

            if drone.flight_phase not in (FlightPhase.GROUNDED, FlightPhase.FAILED):
                drone.flight_time_s += dt
            drone.last_update_s = t

            sim.comm_bus.update_position(drone.drone_id, drone.position.copy())

            # 7. 텔레메트리 송신 (5틱마다 ≈ 0.5s)
            if tick_count % 5 == 0 and drone.comms_status != CommsStatus.LOST:
                sim.comm_bus.send(
                    CommMessage(
                        sender_id=drone.drone_id,
                        receiver_id="CONTROLLER",
                        payload=TelemetryMessage(
                            drone_id=drone.drone_id,
                            position=drone.position.tolist(),
                            velocity=drone.velocity.tolist(),
                            battery_pct=drone.battery_pct,
                            flight_phase=drone.flight_phase.name,
                            timestamp_s=t,
                            is_registered=(drone.profile_name != "ROGUE"),
                            profile_name=drone.profile_name,
                        ),
                        sent_time=t,
                        channel="telemetry",
                    )
                )

    # ── 속도 결정 ──────────────────────────────────────────────

    def _next_target(self, drone: DroneState) -> np.ndarray | None:
        """지나온 경유점(이륙 구간의 출발점 중복 포함)을 건너뛰고 다음 목표점을 돌려준다."""
        points = drone.waypoints
        while drone.current_waypoint_idx < len(points):
            i = drone.current_waypoint_idx
            point, here = np.asarray(points[i], dtype=float)[:2], drone.position[:2]
            reached = float(np.linalg.norm(point - here)) < self.WAYPOINT_TOL
            # 회피하느라 비켜 지나간 경유점으로 되돌아가지 않는다
            passed = i > 0 and float(np.dot(here - point, point - np.asarray(points[i - 1], dtype=float)[:2])) > 0
            if not (reached or passed):
                break
            drone.current_waypoint_idx += 1
        return drone.target

    def _cruise_velocity(self, drone, profile, toward, altitude: float, turn_rad: float = 0.0) -> np.ndarray:
        """목표점을 향해 순항 속도로 날면서 상승률 한도 안에서 고도를 맞춘다."""
        course = float(np.arctan2(toward[1] - drone.position[1], toward[0] - drone.position[0])) + turn_rad
        climb = profile.climb_rate_ms
        return np.array([
            profile.cruise_speed_ms * np.cos(course),
            profile.cruise_speed_ms * np.sin(course),
            float(np.clip((altitude - drone.position[2]) * 0.4, -climb, climb)),
        ])

    def _approach_velocity(self, drone, profile) -> np.ndarray:
        """거리에 맞춰 속도를 줄이고 바람만큼 맞받아, 지나치거나 밀려나지 않고 자리 위에 선다."""
        to_goal = (drone.goal - drone.position)[:2]
        ground = to_goal * min(self.APPROACH_GAIN, profile.cruise_speed_ms / float(np.linalg.norm(to_goal)))
        return _clamp_speed(ground - self._wind[:2], profile.max_speed_ms)

    def _evasive_velocity(self, drone, profile, force: np.ndarray, dt: float) -> np.ndarray:
        """EVADE_APF는 척력으로 가속하고, 나머지 권고는 경로를 따라가며 고도나 방향을 바꾼다."""
        target = self._next_target(drone)
        if self._maneuver != AdvisoryGenerator.EVADE_APF and target is not None:
            return self._cruise_velocity(drone, profile, target, self._evade_alt, self._turn_rad)
        velocity = _clamp_speed(self._air_velocity + force * dt, profile.max_speed_ms)
        velocity[2] = np.clip(velocity[2], -profile.climb_rate_ms, profile.climb_rate_ms)
        return velocity

    # ── 상태 머신 ──────────────────────────────────────────────

    def _state_machine(self, drone, dt, profile, force, t, sim):
        """비행 FSM 전이 처리 — GROUNDED/TAKEOFF/ENROUTE/EVADING/HOLDING/LANDING/RTL/FAILED 상태 갱신"""
        phase = drone.flight_phase

        if phase == FlightPhase.GROUNDED:
            self._home = None
            if self._pending_since is not None:
                if t < self._pending_since + self._clearance_timeout:
                    return
                sim.analytics.record_event(
                    "CLEARANCE_TIMEOUT", t, drone_id=drone.drone_id, request_timestamp_s=self._pending_since,
                )
                self._pending_since = None
            if drone.profile_name == "ROGUE":  # 허가를 받지 않고 곧장 목적지로 뜬다
                if t >= self._retry_after and self._can_depart():
                    drone.waypoints = []
                    drone.flight_phase = FlightPhase.TAKEOFF
                    sim.analytics.record_event("INTRUSION_STARTED", t, intruder_id=drone.drone_id)
                return
            if t >= self._retry_after and self._can_depart() and sim.rng.random() < 0.012:
                self._pending_since = t
                drone.waypoints = []
                drone.current_waypoint_idx = 0
                sim._request_clearance(drone, t)

        elif phase == FlightPhase.TAKEOFF:
            if drone.position[2] < self.CRUISE_ALT - 2.0:
                drone.velocity = np.array([0.0, 0.0, self.TAKEOFF_RATE])
                drone.position[2] += self.TAKEOFF_RATE * dt
            else:
                drone.position[2] = self.CRUISE_ALT
                drone.velocity = np.zeros(3)
                drone.flight_phase = FlightPhase.ENROUTE

        elif phase == FlightPhase.ENROUTE:
            if drone.goal is None:
                if sim.analytics:
                    sim.analytics.record_event("ENROUTE_NO_GOAL_LANDING", t, drone_id=drone.drone_id)
                drone.flight_phase = FlightPhase.LANDING
                return
            target = self._next_target(drone)
            # leg 완료 판정은 '목표(goal) 도달' 기준으로만 한다.
            # (중간/동일좌표 waypoint 도달을 leg 완료로 오인하지 않도록)
            dist_goal_xy = float(np.linalg.norm((drone.goal - drone.position)[:2]))
            if dist_goal_xy < self.LANDING_TOL:
                # 구간(leg) 완료 — 실제/계획 거리 기록 (경로 효율 산정용)
                if sim.analytics is not None:
                    leg_actual = drone.distance_flown_m - drone.leg_start_distance_m
                    sim.analytics.record_completed_leg(
                        drone.drone_id, leg_actual, drone.planned_distance_m
                    )
                drone.flight_phase = FlightPhase.LANDING
                return
            drone.velocity = self._cruise_velocity(drone, profile, target, self.CRUISE_ALT)
            if dist_goal_xy < self.WAYPOINT_TOL:
                drone.velocity[:2] = self._approach_velocity(drone, profile)

        elif phase == FlightPhase.EVADING:
            if drone.evade_end_s is None or t >= drone.evade_end_s:
                drone.evade_end_s = None
                drone.flight_phase = FlightPhase.LANDING if drone.goal is None else FlightPhase.ENROUTE
            else:
                drone.velocity = self._evasive_velocity(drone, profile, force, dt)

        elif phase == FlightPhase.HOLDING:
            drone.velocity = np.zeros(3)
            if drone.hold_start_s is None:
                drone.hold_start_s = t
            lost = drone.comms_status == CommsStatus.LOST
            if t > drone.hold_start_s + (self._loiter_s if lost else self.HOLD_S):
                drone.hold_start_s = None
                if drone.failure_type == FailureType.GPS_LOSS:
                    drone.flight_phase = FlightPhase.LANDING  # 위치를 모르므로 그 자리에 내린다
                else:
                    drone.flight_phase = FlightPhase.RTL if lost else FlightPhase.ENROUTE

        elif phase == FlightPhase.LANDING:
            if drone.position[2] > 1.5:
                drone.velocity = np.array([0.0, 0.0, -self.LAND_RATE])
                drone.position[2] -= self.LAND_RATE * dt
            else:
                drone.position[2] = 0.0
                drone.velocity = np.zeros(3)
                drone.flight_phase = FlightPhase.GROUNDED
                drone.failure_type = FailureType.NONE
                drone.battery_pct = min(100.0, drone.battery_pct + 40.0)
                sim._assign_goal(drone)
                sim.analytics.record_planned_distance(drone.drone_id, drone.planned_distance_m)

        elif phase == FlightPhase.FAILED:
            if drone.position[2] > 0.0:
                drone.position[2] = max(0.0, drone.position[2] - self.FAIL_RATE * dt)
                drone.velocity = np.array([0.0, 0.0, -self.FAIL_RATE])
            else:
                drone.position[2] = 0.0
                drone.velocity = np.zeros(3)
                drone.flight_phase = FlightPhase.GROUNDED

        elif phase == FlightPhase.RTL:
            if self._home is None:
                # 통신이 끊긴 기체도 내릴 자리는 안다고 가정한다 (이륙 전에 비상 착륙 자리를 정해 두는 절차)
                pads = list(sim.landing_pads.values())
                pads = [p for p in pads if not sim.planner.in_no_fly_zone(p)] or pads
                pad = min(pads, key=lambda p: float(np.linalg.norm(p[:2] - drone.position[:2])))
                self._home = sim._free_slot(pad, drone)
                self._home[2] = self._rtl_alt
            drone.goal = self._home.copy()
            drone.waypoints = []
            dist_home_xy = float(np.linalg.norm((self._home - drone.position)[:2]))
            if drone.position[2] < self._rtl_alt - 2.0:
                drone.velocity = np.array([0.0, 0.0, self.TAKEOFF_RATE])
            elif dist_home_xy < self.LANDING_TOL:
                drone.flight_phase = FlightPhase.LANDING
            else:
                drone.velocity = self._cruise_velocity(drone, profile, self._home, self._rtl_alt)
                if dist_home_xy < self.WAYPOINT_TOL:
                    drone.velocity[:2] = self._approach_velocity(drone, profile)
                drone.velocity[:2] += force[:2] * dt

    def _handle_comms(self, drone, t, profile):
        """통신 단절(LOST) 드론을 HOLDING 상태로 전환 (RTL/LANDING/FAILED/GROUNDED 상태는 유지)"""
        if drone.comms_status == CommsStatus.LOST and drone.flight_phase not in (
            FlightPhase.RTL,
            FlightPhase.LANDING,
            FlightPhase.FAILED,
            FlightPhase.GROUNDED,
            FlightPhase.HOLDING,
        ):
            drone.flight_phase = FlightPhase.HOLDING
            drone.hold_start_s = None

    def _handle_failure(self, drone, t):
        """장애 유형별 처리 — MOTOR_FAILURE: FAILED 전환, GPS_LOSS: 제자리 대기 후 착륙"""
        if drone.failure_type == FailureType.MOTOR_FAILURE:
            drone.flight_phase = FlightPhase.FAILED
        elif drone.failure_type == FailureType.GPS_LOSS and drone.flight_phase in (
            FlightPhase.TAKEOFF, FlightPhase.ENROUTE, FlightPhase.EVADING, FlightPhase.RTL,
        ):
            drone.flight_phase = FlightPhase.HOLDING
            drone.hold_start_s = None


# 하위 호환 별칭 — 기존 코드가 _DroneAgent를 직접 import하는 경우를 위해 (compat alias)
_DroneAgent = DroneAgent
