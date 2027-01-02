"""어드바이저리 생명주기 관리 및 충돌 회피 어드바이저리 생성기"""
from __future__ import annotations

import math
import uuid
from collections.abc import Callable

import numpy as np


def new_advisory_id() -> str:
    """``new_advisory_id`` 동작을 수행한다."""
    return f"ADV-{uuid.uuid4().hex[:8].upper()}"


class AdvisoryGenerator:
    """
    충돌 회피 어드바이저리 생성기.

    CPA 정보를 기반으로 기하학적 분류를 통해
    CLIMB / DESCEND / TURN_LEFT / TURN_RIGHT / HOLD / EVADE_APF 어드바이저리를 생성.

    Parameters
    ----------
    separation_lateral_m:  수평 최소 분리 기준 (m)
    separation_vertical_m: 수직 최소 분리 기준 (m)
    min_altitude_m:        순항 최저 고도 (m). 하강 권고는 이 고도 아래로 내려가지 않는다.
    """

    CLIMB       = "CLIMB"
    DESCEND     = "DESCEND"
    TURN_LEFT   = "TURN_LEFT"
    TURN_RIGHT  = "TURN_RIGHT"
    HOLD        = "HOLD"
    EVADE_APF   = "EVADE_APF"
    RTL         = "RTL"

    # 회피 기동 어드바이저리 집합 (HOLD/RTL 제외)
    EVASION_TYPES: frozenset[str] = frozenset([CLIMB, DESCEND, TURN_LEFT, TURN_RIGHT, EVADE_APF])

    # 고도를 바꿀 수 없을 때, 이보다 급하면 선회 대신 척력에 맡긴다. 척력은 주변 기체를 모두 고려한다.
    URGENT_CPA_S = 8.0
    # 상승률 3.5 m/s로 수직 분리 15 m를 벌리는 데 걸리는 시간. 이때까지는 고도 변경이 먼저다.
    # 척력은 정면으로 마주친 기체를 옆으로 밀지 못한다.
    VERTICAL_MIN_CPA_S = 4.0

    DEFAULT_CLIMB_M    = 20.0
    DEFAULT_TURN_DEG   = 30.0
    DEFAULT_DURATION_S = 30.0

    def __init__(
        self,
        separation_lateral_m: float = 50.0,
        separation_vertical_m: float = 15.0,
        min_altitude_m: float = 30.0,
    ) -> None:
        """인스턴스를 초기화한다."""
        self.sep_lat  = separation_lateral_m
        self.sep_vert = separation_vertical_m
        self.min_alt  = min_altitude_m

    # ── 공개 API ──────────────────────────────────────────────

    def generate(
        self,
        target,
        threat,
        cpa_dist_m: float,
        cpa_t_s: float,
        now: float = 0.0,
        now_s: float | None = None,
        level_free: Callable[[float], bool] | None = None,
    ):
        """
        기하학적 분류로 어드바이저리 유형 및 크기 결정.

        Parameters
        ----------
        target:     어드바이저리를 받을 드론 (낮은 우선순위)
        threat:     위협 드론 (높은 우선순위)
        cpa_dist_m: Closest Point of Approach 거리 (m)
        cpa_t_s:    CPA까지 남은 시간 (s)
        now:        현재 시각 (기본 파라미터)
        now_s:      현재 시각 (별칭, now보다 우선)
        level_free: 그 고도로 피해도 제3의 기체와 만나지 않는지 알려 주는 함수 (없으면 확인하지 않음)
        """
        from src.airspace_control.comms.message_types import ResolutionAdvisory

        current_time = now_s if now_s is not None else now

        adv_type, magnitude = self._classify(target, threat, cpa_t_s, level_free)

        # 긴박도에 따른 유효 시간 조정
        if cpa_t_s < 10.0:
            duration = max(cpa_t_s * 3.0, 10.0)
        elif cpa_t_s < 30.0:
            duration = cpa_t_s * 2.0
        else:
            duration = self.DEFAULT_DURATION_S

        return ResolutionAdvisory(
            advisory_id=new_advisory_id(),
            target_drone_id=target.drone_id,
            advisory_type=adv_type,
            magnitude=magnitude,
            duration_s=float(duration),
            timestamp_s=current_time,
            conflict_pair=threat.drone_id,
        )

    def generate_lost_link_sequence(
        self,
        drone,
        loiter_s: float = 30.0,
        rtl_alt_m: float = 80.0,
        now: float = 0.0,
    ) -> list:
        """
        통신 두절(Lost-Link) 3단계 어드바이저리 시퀀스 생성.

        1. HOLD   — loiter_s 동안 현 위치 선회 대기
        2. CLIMB  — RTL 고도까지 상승
        3. RTL    — 귀환 비행 개시

        Returns
        -------
        list[ResolutionAdvisory]  길이 3
        """
        from src.airspace_control.comms.message_types import ResolutionAdvisory

        did = drone.drone_id

        hold = ResolutionAdvisory(
            advisory_id=new_advisory_id(),
            target_drone_id=did,
            advisory_type=self.HOLD,
            magnitude=loiter_s,
            duration_s=loiter_s,
            timestamp_s=now,
            conflict_pair=None,
        )

        climb = ResolutionAdvisory(
            advisory_id=new_advisory_id(),
            target_drone_id=did,
            advisory_type=self.CLIMB,
            magnitude=rtl_alt_m,
            duration_s=30.0,
            timestamp_s=now + loiter_s,
            conflict_pair=None,
        )

        rtl = ResolutionAdvisory(
            advisory_id=new_advisory_id(),
            target_drone_id=did,
            advisory_type=self.RTL,
            magnitude=0.0,
            duration_s=600.0,
            timestamp_s=now + loiter_s + 30.0,
            conflict_pair=None,
        )

        return [hold, climb, rtl]

    # ── 내부 분류 로직 ────────────────────────────────────────

    def _classify(
        self, target, threat, cpa_t_s: float, level_free: Callable[[float], bool] | None = None,
    ) -> tuple[str, float]:
        """
        3D 기하학 기반 어드바이저리 분류 (개선 v2).

        분류 계층:
        1. FAILED 위협 → HOLD
        2. 수직으로 벌어져 있는데 내가 상대 고도로 다가가는 중 → 벌어진 쪽에 머묾
        3. 수직 분리 부족, 비어 있는 고도가 있고 시간이 됨 → 고도 변경
        4. CPA < URGENT_CPA_S → EVADE_APF (긴박)
        5. 상대 방위·접근 각도 기반 정밀 수평 기동
        """
        from src.airspace_control.agents.drone_state import FlightPhase

        # 위협 드론이 FAILED 상태이면 HOLD
        if hasattr(threat, 'flight_phase') and threat.flight_phase == FlightPhase.FAILED:
            return self.HOLD, 0.0

        rel_pos = threat.position - target.position
        dz = float(rel_pos[2])
        dx = float(rel_pos[0])
        dy = float(rel_pos[1])

        # 상대 속도 분석
        rel_vel = threat.velocity - target.velocity
        closing_speed = -float(np.dot(rel_vel, rel_pos / max(np.linalg.norm(rel_pos), 1e-3)))

        # 고도 기동량: 분리 기준의 1.5배 (안전 여유)
        climb_mag = self.sep_vert * 1.5

        # ── 회피를 마치고 순항 고도로 돌아가다 그 고도의 기체와 만나는 경우: 돌아가기를 멈춘다 ──
        if abs(dz) >= self.sep_vert and target.velocity[2] * dz > 0.0 and threat.velocity[2] * dz >= 0.0:
            away = max(climb_mag - abs(dz), 1.0)
            if level_free is None or level_free(float(target.position[2]) - math.copysign(away, dz)):
                return (self.DESCEND if dz > 0.0 else self.CLIMB), away

        # ── 수직 분리 부족: 수직 기동 ──
        if abs(dz) < self.sep_vert and cpa_t_s >= self.VERTICAL_MIN_CPA_S:
            # 위협이 위 → 하강부터 (내려갈 공간이 있을 때), 아래 → 상승부터. 다른 기체가 쓰는 고도는 피한다
            altitude = float(target.position[2])
            options = [(self.CLIMB, altitude + climb_mag)]
            if altitude - climb_mag >= self.min_alt:
                options.insert(0 if dz >= 0.0 else 1, (self.DESCEND, altitude - climb_mag))
            for kind, level in options:
                if level_free is None or level_free(level):
                    return kind, climb_mag

        if cpa_t_s < self.URGENT_CPA_S:
            return self.EVADE_APF, 0.0

        # ── 수평 기동: 360° 정밀 방위 분류 ──
        target_speed = float(np.linalg.norm(target.velocity[:2]))
        if target_speed < 0.5:
            # 거의 정지 상태 → 빠른 회피
            return self.TURN_RIGHT, 45.0

        heading = math.atan2(target.velocity[1], target.velocity[0])
        bearing = math.atan2(dy, dx)
        angle_diff = _wrap_angle(bearing - heading)

        # 접근 각도에 따른 선회 크기 조절
        # 정면 접근 (±30°) → 큰 선회 (45°)
        # 측면 접근 (30°~90°) → 중간 선회 (30°)
        # 후방 접근 (>90°) → 작은 선회 또는 속도 조절
        abs_angle = abs(angle_diff)

        if abs_angle < math.radians(30):
            # 정면 충돌 — 큰 선회 + 접근속도 비례 증가
            turn_deg = min(45.0 + closing_speed * 1.5, 60.0)
            # 우측 통행 규칙 (ICAO 준수): 정면 접근 시 우선회
            return self.TURN_RIGHT, turn_deg
        elif abs_angle < math.radians(90):
            # 측면 접근 — 위협 반대 방향으로 선회
            turn_deg = 30.0 + closing_speed * 0.8
            if angle_diff > 0:
                return self.TURN_LEFT, min(turn_deg, 45.0)  # 위협이 우측 → 좌선회
            else:
                return self.TURN_RIGHT, min(turn_deg, 45.0)  # 위협이 좌측 → 우선회
        elif abs_angle < math.radians(150):
            # 후측면 교차 — 소폭 선회
            turn_deg = 20.0
            if angle_diff > 0:
                return self.TURN_LEFT, turn_deg
            else:
                return self.TURN_RIGHT, turn_deg
        else:
            # 후방 추월 — 수직 분리로 해결
            if dz >= 0:
                return self.DESCEND, self.sep_vert
            else:
                return self.CLIMB, self.sep_vert


def _wrap_angle(a: float) -> float:
    """각도를 (-π, π] 범위로 정규화 (O(1) 모듈러 연산)"""
    return (a + math.pi) % (2 * math.pi) - math.pi
