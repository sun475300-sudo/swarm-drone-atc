"""
대시보드 시뮬레이션 루프.

명령행과 같은 SwarmSimulator를 조금씩 진행시키고, 화면에 필요한 궤적과 지표를 모은다.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import numpy as np

from src.airspace_control.agents.drone_state import CommsStatus, FlightPhase

if TYPE_CHECKING:
    from visualization._domain import SimState


def advance(sim: SimState, seconds: float) -> None:
    """시뮬레이션을 seconds만큼 진행한다."""
    started = time.perf_counter()
    with sim.lock:
        previous_second = int(sim.t)
        sim.t = round(sim.t + seconds, 6)
        sim.engine.env.run(until=sim.t)

        for drone_id, drone in sim.drones.items():
            trail = sim.trails.setdefault(drone_id, [])
            trail.append(tuple(float(v) for v in drone.position))
            del trail[:-sim.trail_len]

        elapsed = int(sim.t) - previous_second
        if elapsed:
            _update_monitors(sim, float(elapsed))

    sim.tick_times_ms.append((time.perf_counter() - started) * 1000)
    del sim.tick_times_ms[:-sim.max_tick_history]


def _update_monitors(sim: SimState, elapsed_s: float) -> None:
    """1초마다 지표, 위협 평가, 구역, SLA, 타임라인을 갱신한다."""
    drones = list(sim.drones.values())
    flying = [d for d in drones if d.is_active]
    evading = sum(d.flight_phase == FlightPhase.EVADING for d in drones)

    sim.metrics.record(
        t=sim.t, drones=drones, conflicts=sim.conflicts, collisions=sim.collisions,
        near_misses=sim.near_misses, advisories=sim.advisories, dt=elapsed_s,
    )
    sim.threat_matrix = sim.threat_engine.priority_matrix(sim.threat_engine.assess(
        collision_count=sim.collisions,
        near_miss_count=sim.near_misses,
        rogue_count=sum(d.profile_name == "ROGUE" for d in flying),
        wind_speed=float(np.linalg.norm(sim.wind[:2])),
        failure_count=sum(d.is_failed for d in drones),
        comms_loss_count=sum(d.comms_status == CommsStatus.LOST for d in flying),
        low_battery_count=sum(d.battery_pct < 20 for d in flying),
        evading_count=evading,
    ))
    for drone in flying:
        sim.sector_mgr.update_drone_position(drone.drone_id, drone.position)

    records = sim.conflicts + sim.collisions
    comm = sim.engine.comm_bus.stats
    sim.sla_violations = sim.sla_monitor.check(
        collision_count=sim.collisions,
        near_miss_count=sim.near_misses,
        conflict_resolution_rate_pct=100.0 * (1.0 - sim.collisions / records) if records else 100.0,
        comm_drop_rate=comm["dropped"] / max(comm["sent"], 1),
    )

    reported = next(
        (e.details["count"] for e in reversed(sim.timeline._events) if e.event_type == "COLLISION"), 0
    )
    if sim.collisions > reported:
        sim.timeline.add(event_type="COLLISION", t=sim.t, severity="CRITICAL", details={"count": sim.collisions})
    if evading:
        sim.timeline.add(
            event_type="EVADING", t=sim.t, severity="HIGH" if evading >= 3 else "MEDIUM", details={"count": evading},
        )


def _sim_loop(sim: SimState) -> None:
    """백그라운드 스레드: 1배속에서 0.05초마다 시뮬레이션 0.1초를 진행한다."""
    while True:
        started = time.monotonic()
        if sim.running:
            advance(sim, sim.dt * max(0.25, sim.speed_multiplier))
        time.sleep(max(0.0, 0.05 - (time.monotonic() - started)))
