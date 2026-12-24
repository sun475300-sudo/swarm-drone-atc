"""충돌 조우 배치 — 두 기체가 같은 시각에 같은 지점에서 만나도록 쌍으로 띄운다."""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from src.airspace_control.agents.drone_profiles import DRONE_PROFILES
from src.airspace_control.agents.drone_state import FlightPhase

if TYPE_CHECKING:
    from simulation.simulator import SwarmSimulator

# 조우 형태 → (두 진행 방향의 사잇각, 두 번째 기체의 기종). 추월은 같은 방향의 빠른 기체가 뒤에서 온다
GEOMETRIES = {
    "head_on": (180.0, "COMMERCIAL_DELIVERY"),
    "crossing": (90.0, "COMMERCIAL_DELIVERY"),
    "converging": (30.0, "COMMERCIAL_DELIVERY"),
    "overtake": (0.0, "EMERGENCY"),
}
CELL_M = 1600.0  # 조우 지점 간격. 이웃한 쌍의 비행 구간이 거의 겹치지 않는다


def place_encounters(sim: SwarmSimulator, spec: dict) -> None:
    """이미 만들어진 드론을 앞에서부터 두 기씩 묶어 조우 위치에 순항 상태로 옮긴다."""
    meeting_s, noise_m = float(spec["time_to_meeting_s"]), float(spec["position_noise_m"])
    kinds = list(spec["geometries"])
    reach = max(p.cruise_speed_ms for p in DRONE_PROFILES.values()) * meeting_s
    limit = (sim.bounds_m * 0.9 - reach) // CELL_M * CELL_M
    cells = np.arange(-limit, limit + 1, CELL_M)
    points = [np.array([x, y, 60.0]) for x in cells for y in cells if not sim.planner.in_no_fly_zone(np.array([x, y]))]
    drones = list(sim._drones.values())
    if len(drones) > 2 * len(points):
        raise ValueError(f"encounters: at most {2 * len(points)} drones fit in this airspace")

    for i, meeting in enumerate(points[: len(drones) // 2]):
        angle, second = GEOMETRIES[kinds[i % len(kinds)]]
        course = float(sim.rng.uniform(0, 360))
        for drone, deg, profile in (
            (drones[2 * i], course, "COMMERCIAL_DELIVERY"), (drones[2 * i + 1], course + angle, second),
        ):
            leg = np.array([np.cos(np.radians(deg)), np.sin(np.radians(deg)), 0.0])
            leg *= DRONE_PROFILES[profile].cruise_speed_ms * meeting_s
            drone.profile_name = profile
            drone.position = meeting - leg
            drone.position[:2] += sim.rng.normal(0.0, noise_m, 2)
            drone.goal = meeting + leg
            drone.velocity = leg / meeting_s
            drone.planned_distance_m = float(np.linalg.norm(drone.goal - drone.position))
            drone.flight_phase = FlightPhase.ENROUTE
