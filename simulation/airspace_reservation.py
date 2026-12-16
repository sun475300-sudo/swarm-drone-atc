"""
공역 예약 시스템
================
4D 시공간 슬롯 예약 + 충돌 방지 + 취소.

사용법:
    ar = AirspaceReservation(grid_size=100)
    ok = ar.reserve("d1", sector=(2, 3), t_start=0, t_end=60)
    conflicts = ar.check_conflicts("d2", sector=(2, 3), t_start=30, t_end=90)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass
class Reservation:
    """공역 예약"""
    reservation_id: str
    drone_id: str
    sector: tuple[int, int]
    altitude_band: tuple[float, float]  # (min_alt, max_alt)
    t_start: float
    t_end: float
    priority: int = 3  # 1=highest
    active: bool = True


class AirspaceReservation:
    """가상 구역 예약표. 시간과 고도 구간은 시작을 포함하고 끝을 제외한다."""

    def __init__(
        self,
        grid_size: float = 100.0,
        max_reservations: int = 1000,
    ) -> None:
        """활성 예약은 보존하고, 저장 한도에 도달하면 취소된 자리만 재사용한다."""
        if max_reservations < 1:
            raise ValueError("max_reservations must be positive")
        self._grid_size = grid_size
        self._max_reservations = max_reservations
        self._reservations: dict[str, Reservation] = {}
        self._counter = 0

    def reserve(
        self,
        drone_id: str,
        sector: tuple[int, int],
        t_start: float,
        t_end: float,
        altitude_band: tuple[float, float] = (0, 120),
        priority: int = 3,
    ) -> str | None:
        """등록된 예약 ID를 반환한다. 우선순위나 용량 때문에 거절하면 None을 반환한다."""
        conflicts = self.check_conflicts(drone_id, sector, t_start, t_end, altitude_band)
        # 모든 거절 조건을 먼저 확인해 기존 예약이 일부만 취소되지 않도록 한다.
        if any(c.priority <= priority for c in conflicts):
            return None
        if len(self._reservations) >= self._max_reservations:
            reusable = next((r for r in self._reservations.values() if not r.active), None)
            if reusable is None and not conflicts:
                return None
            # 새 예약이 대체하는 항목도 한 자리를 확보할 수 있다.
            slot = reusable if reusable is not None else conflicts[0]
            del self._reservations[slot.reservation_id]

        self._counter += 1
        rid = f"R{self._counter:05d}"

        # 낮은 우선순위 예약 취소
        for c in conflicts:
            c.active = False

        reservation = Reservation(
            reservation_id=rid,
            drone_id=drone_id,
            sector=sector,
            altitude_band=altitude_band,
            t_start=t_start,
            t_end=t_end,
            priority=priority,
        )
        self._reservations[rid] = reservation

        return rid

    def check_conflicts(
        self,
        drone_id: str,
        sector: tuple[int, int],
        t_start: float,
        t_end: float,
        altitude_band: tuple[float, float] = (0, 120),
    ) -> list[Reservation]:
        """다른 기체가 같은 구역의 시간과 고도대를 모두 겹쳐 쓰는 예약을 찾는다."""
        for name, (lower, upper) in (("time", (t_start, t_end)), ("altitude", altitude_band)):
            if not (math.isfinite(lower) and math.isfinite(upper) and lower < upper):
                raise ValueError(f"{name} must be a finite, increasing interval")
        conflicts = []
        for r in self._reservations.values():
            if not r.active or r.drone_id == drone_id:
                continue
            if r.sector != sector:
                continue
            # 시간 겹침 검사
            if r.t_start >= t_end or r.t_end <= t_start:
                continue
            # 고도 겹침 검사
            if r.altitude_band[0] >= altitude_band[1] or r.altitude_band[1] <= altitude_band[0]:
                continue
            conflicts.append(r)
        return conflicts

    def cancel(self, reservation_id: str) -> bool:
        """저장된 예약을 비활성화한다."""
        r = self._reservations.get(reservation_id)
        if r:
            r.active = False
            return True
        return False

    def get_drone_reservations(self, drone_id: str) -> list[Reservation]:
        """해당 기체의 취소되지 않은 예약을 반환한다."""
        return [r for r in self._reservations.values() if r.drone_id == drone_id and r.active]

    def active_reservations(self, t: float | None = None) -> list[Reservation]:
        """취소되지 않은 전체 예약 또는 시각 t에 사용 중인 예약을 반환한다."""
        result = [r for r in self._reservations.values() if r.active]
        if t is not None:
            result = [r for r in result if r.t_start <= t < r.t_end]
        return result

    def sector_schedule(self, sector: tuple[int, int]) -> list[Reservation]:
        """해당 구역의 예약을 시작 시각 순으로 정렬한다."""
        return sorted(
            [r for r in self._reservations.values() if r.sector == sector and r.active],
            key=lambda r: r.t_start,
        )

    def cleanup_expired(self, t: float) -> int:
        """시각 t까지 종료된 예약을 제거하고 제거 건수를 반환한다."""
        expired = [rid for rid, r in self._reservations.items() if r.t_end <= t]
        for rid in expired:
            del self._reservations[rid]
        return len(expired)

    def summary(self) -> dict[str, Any]:
        """현재 상태 요약을 반환한다."""
        active = [r for r in self._reservations.values() if r.active]
        return {
            "total_reservations": len(self._reservations),
            "active_reservations": len(active),
            "unique_drones": len({r.drone_id for r in active}),
            "unique_sectors": len({r.sector for r in active}),
        }
