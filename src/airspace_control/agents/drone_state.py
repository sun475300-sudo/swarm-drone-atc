"""
DroneState 데이터클래스 — 드론 1기의 완전한 상태 표현
분산 제어 시스템: 각 드론이 자신의 상태를 자율적으로 관리
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

import numpy as np


class FlightPhase(Enum):
    """``FlightPhase`` 관련 기능을 제공한다."""
    GROUNDED = auto()
    TAKEOFF = auto()
    ENROUTE = auto()
    HOLDING = auto()
    LANDING = auto()
    FAILED = auto()
    RTL = auto()          # Return To Launch (Lost-link 자율 복귀)
    EVADING = auto()      # APF 회피 기동 중


class CommsStatus(Enum):
    """``CommsStatus`` 관련 기능을 제공한다."""
    NOMINAL = auto()      # 정상
    DEGRADED = auto()     # 지연/패킷 손실
    LOST = auto()         # 두절 → Lost-link 프로토콜 활성화


class FailureType(Enum):
    """``FailureType`` 관련 기능을 제공한다."""
    NONE = auto()
    MOTOR_FAILURE = auto()       # 즉각 하강
    BATTERY_CRITICAL = auto()    # 비상 착륙
    GPS_LOSS = auto()            # 위치 유지
    COMMS_LOSS = auto()          # 자율 복귀
    SENSOR_FAILURE = auto()      # 감지 불능


@dataclass
class DroneState:
    """드론 1기의 완전한 상태"""
    drone_id: str
    position: np.ndarray             # [x, y, z] NED 좌표 (m)
    velocity: np.ndarray             # [vx, vy, vz] (m/s)
    heading: float = 0.0             # 방위각 (도)
    battery_pct: float = 100.0       # 배터리 잔량 (%)
    flight_phase: FlightPhase = FlightPhase.GROUNDED
    comms_status: CommsStatus = CommsStatus.NOMINAL
    failure_type: FailureType = FailureType.NONE

    # 비행 계획
    goal: np.ndarray | None = None            # 현재 목표 위치
    waypoints: list[np.ndarray] = field(default_factory=list)
    current_waypoint_idx: int = 0

    # 성능 추적
    distance_flown_m: float = 0.0
    planned_distance_m: float = 0.0
    leg_start_distance_m: float = 0.0   # 현재 구간(leg) 시작 시점의 누적 비행거리
    flight_time_s: float = 0.0

    # 드론 프로파일 참조
    profile_name: str = "COMMERCIAL_DELIVERY"

    # 타임스탬프
    last_update_s: float = 0.0

    # 회피/대기 단계 타이밍 (시뮬레이터 관리)
    evade_end_s: float | None = None    # EVADING 단계 종료 시각
    hold_start_s: float | None = None   # HOLDING 단계 시작 시각

    # Voronoi 밀도 관리 (AirspaceController 관리)
    _voronoi_alt_band: str = ""

    def __post_init__(self):
        if not isinstance(self.position, np.ndarray):
            self.position = np.array(self.position, dtype=float)
        if not isinstance(self.velocity, np.ndarray):
            self.velocity = np.array(self.velocity, dtype=float)
        self.battery_pct = float(np.clip(self.battery_pct, 0.0, 100.0))

    @property
    def target(self) -> np.ndarray | None:
        """지금 향하는 지점: 남은 경유점이 있으면 그 점, 없으면 최종 목표."""
        if self.current_waypoint_idx < len(self.waypoints):
            return np.asarray(self.waypoints[self.current_waypoint_idx], dtype=float)
        return self.goal

    @property
    def is_active(self) -> bool:
        """`active` 여부를 반환한다."""
        return self.flight_phase not in (FlightPhase.GROUNDED, FlightPhase.FAILED)

    @property
    def is_airborne(self) -> bool:
        """공중에 있는지 판정한다. 고장으로 내려오는 기체도 포함한다."""
        return self.is_active or (self.flight_phase == FlightPhase.FAILED and float(self.position[2]) > 0.0)

    @property
    def is_failed(self) -> bool:
        """`failed` 여부를 반환한다."""
        return self.failure_type != FailureType.NONE

    @property
    def speed(self) -> float:
        """``speed`` 동작을 수행한다."""
        return float(np.linalg.norm(self.velocity))

    def to_dict(self) -> dict:
        """현재 상태를 사전으로 변환한다."""
        return {
            "drone_id": self.drone_id,
            "position": self.position.tolist(),
            "velocity": self.velocity.tolist(),
            "heading": self.heading,
            "battery_pct": self.battery_pct,
            "flight_phase": self.flight_phase.name,
            "comms_status": self.comms_status.name,
            "failure_type": self.failure_type.name,
            "speed_ms": self.speed,
        }
