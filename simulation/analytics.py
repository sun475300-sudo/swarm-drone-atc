"""
시뮬레이션 분석 / 결과 수집 모듈

SimulationAnalytics — 드론 상태 스냅샷, 이벤트 로그, 지표 계산
SimulationResult    — 최종 결과 데이터클래스 (Monte Carlo 집계용)
"""
from __future__ import annotations

import math
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from src.airspace_control.agents.drone_state import DroneState


@dataclass
class SimulationResult:
    """시뮬레이션 1회 결과 — Monte Carlo 수집 단위"""
    # 안전
    collision_count:  int   = 0
    near_miss_count:  int   = 0

    # 분리 보장
    conflicts_total:        int   = 0
    advisories_issued:      int   = 0
    conflict_resolution_rate_pct: float = 100.0  # 감지 및 충돌 기록 중 비충돌 비율

    # 효율
    route_efficiency_mean: float = 1.0   # 완료 구간 평균 actual/planned 거리 비율 (1.0=직선, 낮을수록 좋음)
    route_efficiency_max:  float = 1.0
    completed_legs:        int   = 0     # 효율 산정에 포함된 완료 비행 구간 수
    total_flight_time_s:   float = 0.0
    total_distance_km:     float = 0.0
    energy_efficiency_wh_per_km: float = 0.0  # 평균 에너지 소모 (Wh/km)
    failures_injected:     int   = 0
    comms_losses_injected: int   = 0

    # 컨트롤러 처리량
    clearances_approved: int   = 0
    clearances_denied:   int   = 0
    clearances_per_sec:  float = 0.0  # 60초 윈도우 평균 처리율

    # 경로 계획
    cbs_attempts:   int = 0
    cbs_successes:  int = 0
    astar_fallbacks: int = 0

    # 통신
    comm_messages_sent:     int = 0
    comm_messages_delivered: int = 0
    comm_messages_dropped:  int = 0
    comm_drop_rate:         float = 0.0

    # 지연 (s)
    advisory_latency_p50: float = 0.0
    advisory_latency_p99: float = 0.0

    # 설정 메타
    seed:          int   = 0
    scenario:      str   = "default"
    duration_s:    float = 0.0
    n_drones:      int   = 0
    config_params: dict  = field(default_factory=dict)
    event_details_omitted: int = 0
    advisory_latency_samples: int = 0
    departures: int = 0
    clearance_timeouts: int = 0
    intrusions: int = 0
    intrusions_detected: int = 0
    intrusion_detection_p90_s: float = 0.0  # 이륙부터 침입 경보까지 걸린 시간

    def to_dict(self) -> dict[str, Any]:
        """현재 상태를 사전으로 변환한다."""
        d = {}
        for f_name in self.__dataclass_fields__:
            v = getattr(self, f_name)
            if isinstance(v, dict):
                continue   # Monte Carlo 집계 시 생략
            d[f_name] = v
        return d

    def to_report_dict(self) -> dict[str, Any]:
        """Keep the numeric Python API compatible while exporting absent samples as null."""
        return report_values(self.to_dict())

    def summary_table(self) -> str:
        """``summary_table`` 동작을 수행한다."""
        rows = [
            ("충돌 수",            str(self.collision_count)),
            ("근접 경고",          str(self.near_miss_count)),
            ("충돌 감지 총계",     str(self.conflicts_total)),
            ("어드바이저리 발령",  str(self.advisories_issued)),
            ("비충돌 기록 비율",   f"{self.conflict_resolution_rate_pct:.1f} %"
                                 if self.conflicts_total + self.collision_count else "N/A (기록 0)"),
            ("미보관 상세 이벤트", str(self.event_details_omitted)),
            ("경로 효율 (평균)",   f"{self.route_efficiency_mean:.3f}" if self.completed_legs else "N/A (완료 0)"),
            ("경로 효율 (최대)",   f"{self.route_efficiency_max:.3f}" if self.completed_legs else "N/A (완료 0)"),
            ("완료 비행 구간",     str(self.completed_legs)),
            ("이륙 승인/거절/시간 초과", f"{self.clearances_approved}/{self.clearances_denied}/{self.clearance_timeouts}"),
            ("모의 이륙 시작", str(self.departures)),
            ("총 비행 거리",       f"{self.total_distance_km:.3f} km"),
            ("에너지 효율",        f"{self.energy_efficiency_wh_per_km:.2f} Wh/km"),
            ("고장 주입",          str(self.failures_injected)),
            ("통신 두절 주입",     str(self.comms_losses_injected)),
            ("CBS 시도/성공",      f"{self.cbs_attempts}/{self.cbs_successes}"),
            ("A* 폴백",            str(self.astar_fallbacks)),
            ("허가 처리율",        f"{self.clearances_per_sec:.1f} /s"),
            ("통신 전송/배달/손실", f"{self.comm_messages_sent}/{self.comm_messages_delivered}/{self.comm_messages_dropped}"),
            ("통신 손실률",        f"{self.comm_drop_rate:.1%}"),
            ("어드바이저리 P50",   f"{self.advisory_latency_p50:.2f} s" if self.advisory_latency_samples else "N/A"),
            ("어드바이저리 P99",   f"{self.advisory_latency_p99:.2f} s" if self.advisory_latency_samples else "N/A"),
        ]
        lines = [
            "┌──────────────────────────────┬──────────────────┐",
            "│ KPI                          │ 값               │",
            "├──────────────────────────────┼──────────────────┤",
        ]
        for k, v in rows:
            lines.append(f"│ {k:<28} │ {v:>16} │")
        lines.append("└──────────────────────────────┴──────────────────┘")
        return "\n".join(lines)

    def check_acceptance(self, thresholds: dict) -> dict[str, bool | None]:
        """Return True, False or None (missing evidence) for each configured check."""
        checks: dict[str, bool | None] = {
            "no_collision": self.collision_count == 0,
            "conflict_res_rate": (
                self.conflict_resolution_rate_pct >= float(thresholds.get("conflict_resolution_rate_pct", 99.5))
                if self.conflicts_total + self.collision_count > 0 else None
            ),
            "route_efficiency": (
                0 < self.route_efficiency_mean <= float(thresholds.get("route_efficiency_max", 1.15))
                if self.completed_legs > 0 else None
            ),
        }
        # Counts are samples, not distinct incidents. Use aggregate flight hours
        # for exposure rates and elapsed simulation time for controller throughput.
        hours = self.total_flight_time_s / 3600
        for key, limit in thresholds.items():
            if key in ("conflict_resolution_rate_pct", "route_efficiency_max"):
                continue
            if key == "collision_rate_per_1000h":
                checks[key] = self.collision_count * 1000 / hours <= limit if hours > 0 else None
            elif key == "near_miss_rate_per_100h":
                checks[key] = self.near_miss_count * 100 / hours <= limit if hours > 0 else None
            elif key == "controller_throughput_min_per_h":
                decisions = self.clearances_approved + self.clearances_denied
                checks[key] = decisions * 3600 / self.duration_s >= limit if self.duration_s > 0 else None
            elif key == "intrusion_detection_p90_s":
                checks[key] = (
                    self.intrusions_detected == self.intrusions and self.intrusion_detection_p90_s <= limit
                    if self.intrusions else None
                )
            elif key in ("advisory_latency_p50_s", "advisory_latency_p99_s"):
                observed = getattr(self, key.removesuffix("_s"))
                checks[key] = observed <= limit if self.advisory_latency_samples else None
            elif key not in checks:
                # No matching measurement (e.g. emergency response time) means no pass.
                checks[key] = None
        return checks


def report_values(row: dict[str, Any]) -> dict[str, Any]:
    """Hide legacy neutral defaults in reports without mutating stored rows."""
    out = dict(row)
    if row.get("completed_legs") == 0:
        for key in ("route_efficiency_mean", "route_efficiency_max"):
            if key in row:
                out[key] = None
    if row.get("conflicts_total") == 0 and row.get("collision_count") == 0:
        if "conflict_resolution_rate_pct" in row:
            out["conflict_resolution_rate_pct"] = None
    if row.get("advisory_latency_samples") == 0:
        for key in ("advisory_latency_p50", "advisory_latency_p99"):
            if key in row:
                out[key] = None
    if row.get("intrusions_detected") == 0:
        out["intrusion_detection_p90_s"] = None
    return out


class SimulationAnalytics:
    """
    실시간 이벤트 수신 + 1 Hz 스냅샷 수집.
    run() 종료 후 finalize()로 SimulationResult를 반환한다.
    """

    MAX_EVENTS = 50_000
    MAX_SNAPSHOTS = 100_000  # 메모리 제한: ~100대 × 600초 / 5초 간격

    def __init__(self, cfg: dict) -> None:
        """인스턴스를 초기화한다."""
        self._cfg = cfg
        self._save_traj = bool(cfg.get("logging", {}).get("save_trajectory", True))

        self._save_events = bool(cfg.get("logging", {}).get("save_events", True))
        self._events:      list[dict] = []
        self._snapshots:   list[dict] = []
        self._adv_latencies: list[float] = []
        self._intrusion_start: dict[str, float] = {}
        self._intrusion_latencies: list[float] = []
        self._event_counts: Counter[str] = Counter()

        self._dist_actual:  dict[str, float] = {}  # drone_id → actual m
        self._dist_planned: dict[str, float] = {}
        self._leg_efficiencies: list[float] = []   # 완료된 구간별 actual/planned 비율
        self._flight_time:  dict[str, float] = {}
        self._battery_initial: dict[str, float] = {}
        self._battery_last: dict[str, float] = {}
        self._energy_used_wh: Counter[str] = Counter()

        self._cbs_attempts  = 0
        self._cbs_successes = 0
        self._astar_count   = 0
        self._ctrl_cps      = 0.0
        self._comm_sent      = 0
        self._comm_delivered = 0
        self._comm_dropped   = 0

        self._start_wall = time.monotonic()

    # ── 이벤트 기록 ──────────────────────────────────────────

    def record_event(self, event_type: str, t: float, **kwargs) -> None:
        """Count every event even if its detailed record cannot be kept."""
        self._event_counts[event_type] += 1
        if event_type == "INTRUSION_STARTED":
            self._intrusion_start[kwargs["intruder_id"]] = t
        elif event_type == "INTRUSION_DETECTED" and kwargs.get("intruder_id") in self._intrusion_start:
            self._intrusion_latencies.append(t - self._intrusion_start[kwargs["intruder_id"]])
        if self._save_events and len(self._events) < self.MAX_EVENTS:
            self._events.append({**kwargs, "type": event_type, "t": t})

    @property
    def event_counts(self) -> dict[str, int]:
        """Return independent totals including records omitted from the detail log."""
        return dict(self._event_counts)

    def record_advisory_latency(self, latency_s: float) -> None:
        """`advisory latency` 정보를 기록한다."""
        if math.isfinite(latency_s) and latency_s >= 0:
            self._adv_latencies.append(latency_s)

    # ── 스냅샷 ──────────────────────────────────────────────

    def record_snapshot(
        self,
        drones: dict[str, DroneState],
        t: float,
    ) -> None:
        """`snapshot` 정보를 기록한다."""
        self.record_rollups(drones)
        if not self._save_traj:
            return
        # 메모리 최적화: 5초 간격 샘플링 (1Hz 전체 → 0.2Hz)
        if hasattr(self, '_last_snapshot_t') and t - self._last_snapshot_t < 5.0:
            # 거리/시간만 갱신 (경로 효율 계산용)
            return
        self._last_snapshot_t = t
        for did, d in drones.items():
            if len(self._snapshots) >= self.MAX_SNAPSHOTS:
                break
            self._snapshots.append({
                "t":       t,
                "id":      did,
                "x":       float(d.position[0]),
                "y":       float(d.position[1]),
                "z":       float(d.position[2]),
                "spd":     float(d.speed),
                "bat":     float(d.battery_pct),
                "phase":   d.flight_phase.name,
            })

    def record_rollups(self, drones: dict[str, DroneState]) -> None:
        """Track compact per-drone aggregates independent of trajectory logging."""
        for did, d in drones.items():
            self._dist_actual[did] = float(d.distance_flown_m)
            self._flight_time[did] = float(d.flight_time_s)
            battery_pct = float(d.battery_pct)
            self._battery_initial.setdefault(did, battery_pct)
            self._battery_last[did] = battery_pct

    def record_energy_use(self, drone_id: str, watt_hours: float) -> None:
        """Accumulate model draw independently of refills or injected battery changes."""
        if math.isfinite(watt_hours) and watt_hours >= 0:
            self._energy_used_wh[drone_id] += watt_hours

    def record_planned_distance(self, drone_id: str, dist_m: float) -> None:
        """`planned distance` 정보를 기록한다."""
        self._dist_planned[drone_id] = dist_m

    def record_completed_leg(self, drone_id: str, actual_m: float, planned_m: float) -> None:
        """완료된 비행 구간의 경로 효율(actual/planned)을 기록한다.

        경로 효율은 완료된 구간에 대해서만 의미가 있으므로(진행 중 구간은
        actual<planned로 편향됨), 목표 도달 시점에만 호출한다.
        planned_m이 너무 작으면(이착륙 잡음) 무시한다.
        """
        if math.isfinite(planned_m) and math.isfinite(actual_m) and planned_m > 10.0 and actual_m > 0.0:
            self._leg_efficiencies.append(actual_m / planned_m)

    def live_counts(self) -> dict[str, int]:
        """실행 중인 시뮬레이션의 누적 이벤트 수를 독립된 스냅샷으로 반환한다."""
        return {
            "collisions": self._event_counts["COLLISION"],
            "near_misses": self._event_counts["NEAR_MISS"],
            "conflicts": self._event_counts["CONFLICT"],
            "advisories": self._event_counts["ADVISORY_ISSUED"],
        }

    def record_controller_stats(
        self,
        cbs_attempts: int = 0,
        cbs_successes: int = 0,
        astar_count: int = 0,
        clearances_per_sec: float = 0.0,
    ) -> None:
        """컨트롤러 통계 기록 (finalize 전 호출)"""
        self._cbs_attempts = cbs_attempts
        self._cbs_successes = cbs_successes
        self._astar_count = astar_count
        self._ctrl_cps = clearances_per_sec

    def record_comm_stats(
        self,
        sent: int = 0,
        delivered: int = 0,
        dropped: int = 0,
    ) -> None:
        """통신 버스 통계 기록 (finalize 전 호출)"""
        self._comm_sent = sent
        self._comm_delivered = delivered
        self._comm_dropped = dropped

    # ── 최종 결과 ────────────────────────────────────────────

    def finalize(
        self,
        seed: int = 0,
        scenario: str = "default",
        duration_s: float = 0.0,
        n_drones: int = 0,
    ) -> SimulationResult:
        """``finalize`` 동작을 수행한다."""
        # 경로 효율 (actual/planned) — 완료된 구간만 집계.
        # 진행 중인 구간은 actual<planned로 편향되므로 제외한다(완료 구간이
        # 없으면 측정 불가 → 중립값 1.0, completed_legs=0으로 표기).
        completed_legs = len(self._leg_efficiencies)
        eff_mean = float(np.mean(self._leg_efficiencies)) if completed_legs else 1.0
        eff_max  = float(np.max(self._leg_efficiencies))  if completed_legs else 1.0

        # Legacy field name. This is a ratio of event records, not proof of resolution.
        counts = self._event_counts
        total_events = counts["CONFLICT"] + counts["COLLISION"]
        res_rate = 100.0 * (1.0 - counts["COLLISION"] / total_events) if total_events > 0 else 100.0

        # 어드바이저리 지연
        lats = self._adv_latencies
        p50  = float(np.percentile(lats, 50)) if lats else 0.0
        p99  = float(np.percentile(lats, 99)) if lats else 0.0

        total_flight_s  = sum(self._flight_time.values())
        total_dist_km   = sum(self._dist_actual.values()) / 1000.0

        # Each agent reports the actual per-tick draw from its own simulated
        # profile. Keep the net-charge estimate for snapshot-only data sources.
        capacity = float(self._cfg.get("drones", {}).get("battery_capacity_wh", 50.0))
        energy_wh = sum(self._energy_used_wh.values()) + sum(
            max(0.0, self._battery_initial[did] - last) * capacity / 100.0
            for did, last in self._battery_last.items() if did not in self._energy_used_wh
        )
        energy_eff = energy_wh / total_dist_km if total_dist_km >= 0.01 else 0.0

        # 통신 드롭률
        comm_total = self._comm_sent or 0
        comm_drop_rate = self._comm_dropped / max(comm_total, 1)

        return SimulationResult(
            collision_count=counts["COLLISION"],
            near_miss_count=counts["NEAR_MISS"],
            conflicts_total=counts["CONFLICT"],
            advisories_issued=counts["ADVISORY_ISSUED"],
            conflict_resolution_rate_pct=res_rate,
            route_efficiency_mean=eff_mean,
            route_efficiency_max=eff_max,
            completed_legs=completed_legs,
            total_flight_time_s=total_flight_s,
            total_distance_km=total_dist_km,
            energy_efficiency_wh_per_km=energy_eff,
            failures_injected=counts["FAILURE_INJECTED"],
            comms_losses_injected=counts["COMMS_LOSS_INJECTED"],
            event_details_omitted=sum(counts.values()) - len(self._events),
            advisory_latency_samples=len(lats),
            departures=counts["DEPARTURE"],
            clearance_timeouts=counts["CLEARANCE_TIMEOUT"],
            intrusions=len(self._intrusion_start),
            intrusions_detected=len(self._intrusion_latencies),
            intrusion_detection_p90_s=(
                float(np.percentile(self._intrusion_latencies, 90)) if self._intrusion_latencies else 0.0
            ),
            clearances_approved=counts["CLEARANCE_APPROVED"],
            clearances_denied=counts["CLEARANCE_DENIED"],
            clearances_per_sec=self._ctrl_cps,
            cbs_attempts=self._cbs_attempts,
            cbs_successes=self._cbs_successes,
            astar_fallbacks=self._astar_count,
            comm_messages_sent=self._comm_sent,
            comm_messages_delivered=self._comm_delivered,
            comm_messages_dropped=self._comm_dropped,
            comm_drop_rate=comm_drop_rate,
            advisory_latency_p50=p50,
            advisory_latency_p99=p99,
            seed=seed,
            scenario=scenario,
            duration_s=duration_s,
            n_drones=n_drones,
        )

    @property
    def events(self) -> list[dict]:
        """``events`` 동작을 수행한다."""
        return list(self._events)

    @property
    def snapshots(self) -> list[dict]:
        """``snapshots`` 동작을 수행한다."""
        return list(self._snapshots)
