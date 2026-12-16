"""
Monte Carlo 파라미터 스윕
config/monte_carlo.yaml의 quick/full 설정 로드 → 조합 생성 → 병렬 실행
"""
from __future__ import annotations

import itertools
import logging
import math
import time
from pathlib import Path

import numpy as np
import yaml

logger = logging.getLogger("sdacs.monte_carlo")

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "monte_carlo.yaml"


def _load_mc_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _run_single(args: tuple) -> dict:
    """단일 설정 실행 (joblib 워커용) — SwarmSimulator 기반"""
    from simulation.simulator import SwarmSimulator

    config_combo, seed = args
    drone_count = config_combo.get("drone_density", 100)

    # 시나리오 오버라이드 구성
    scenario_cfg: dict = {
        "drones": {"default_count": drone_count},
    }

    # The simulator uses a centred square in km. Previously different
    # area labels were all applied to the same default 10 km square.
    area = float(config_combo.get("area_size_km2", 100.0))
    if not math.isfinite(area) or area <= 0:
        raise ValueError("area_size_km2 must be finite and positive")
    half_side_km = math.sqrt(area) / 2
    scenario_cfg["airspace"] = {
        "area_km2": area,
        "bounds_km": {axis: [-half_side_km, half_side_km] for axis in ("x", "y")},
    }

    # 기상 오버라이드
    wind = config_combo.get("wind_speed_ms", 0)
    wind_dir = config_combo.get("wind_direction_deg", 0)
    if wind > 0:
        scenario_cfg["weather"] = {
            "wind_models": [{"type": "constant", "speed_ms": wind, "direction_deg": wind_dir}],
        }

    # 장애율 오버라이드
    failure_rate = config_combo.get("failure_rate_pct", 0)
    if failure_rate > 0:
        scenario_cfg.setdefault("failure_injection", {})["drone_failure_rate"] = failure_rate / 100.0

    # 통신 손실 오버라이드
    comms_loss = config_combo.get("comms_loss_rate", 0)
    if comms_loss > 0:
        scenario_cfg.setdefault("failure_injection", {})["comms_loss_rate"] = comms_loss

    duration = config_combo.get("duration_s", 600)
    sim = SwarmSimulator(seed=seed, scenario_cfg=scenario_cfg)
    result = sim.run(duration_s=float(duration))

    # SLA 임계값 검증
    thresholds = _load_mc_config().get("acceptance_thresholds", {})
    sla_checks = result.check_acceptance(thresholds) if thresholds else {}
    if False in sla_checks.values():
        status = "failed"
    elif not sla_checks or None in sla_checks.values():
        status = "incomplete"
    else:
        status = "passed"
    measured = result.to_report_dict()

    return {
        **config_combo,
        "seed": seed,
        "collision_count": result.collision_count,
        "near_miss_count": result.near_miss_count,
        "conflicts_total": result.conflicts_total,
        "completed_legs": result.completed_legs,
        "conflict_resolution_rate": measured["conflict_resolution_rate_pct"],
        "route_efficiency": measured["route_efficiency_mean"],
        "total_flight_time_s": result.total_flight_time_s,
        "total_distance_km": result.total_distance_km,
        "energy_efficiency_wh_per_km": result.energy_efficiency_wh_per_km,
        "failures_injected": result.failures_injected,
        "comms_losses_injected": result.comms_losses_injected,
        "sla_pass": status == "passed",
        "sla_status": status,
        "sla_details": sla_checks,
    }


def run_monte_carlo(mode: str = "quick") -> list[dict]:
    """
    Monte Carlo 파라미터 스윕 실행

    Args:
        mode: "quick" 또는 "full"

    Returns:
        결과 리스트 (각 항목 = 1회 실행)
    """
    mc_cfg = _load_mc_config()
    sweep_cfg = mc_cfg.get(f"{mode}_sweep", mc_cfg.get("quick_sweep"))
    parallel_cfg = mc_cfg.get("parallel", {})
    master_seed = mc_cfg.get("master_seed", 42)

    # 파라미터 조합 생성
    param_names = ["drone_density", "area_size_km2", "failure_rate_pct",
                   "comms_loss_rate", "wind_speed_ms", "wind_direction_deg",
                   "duration_s"]
    defaults = {"drone_density": 100, "area_size_km2": 100, "duration_s": 600}
    param_values = [sweep_cfg.get(p, [defaults.get(p, 0)]) for p in param_names]
    n_per_config = sweep_cfg.get("n_per_config", 30)

    combos = list(itertools.product(*param_values))
    total_configs = len(combos)
    total_runs = total_configs * n_per_config

    logger.info(
        "Monte Carlo [%s]: %d configs × %d runs = %d 총 실행",
        mode, total_configs, n_per_config, total_runs,
    )

    # 실행 작업 목록 생성
    tasks = []
    rng = np.random.default_rng(master_seed)
    for combo in combos:
        combo_dict = dict(zip(param_names, combo, strict=False))
        for _run_i in range(n_per_config):
            seed = int(rng.integers(0, 2**31))
            tasks.append((combo_dict, seed))

    # 병렬 실행
    n_workers = parallel_cfg.get("n_workers", -1)
    t0 = time.time()

    try:
        from joblib import Parallel, delayed
        results = Parallel(n_jobs=n_workers, backend="loky")(
            delayed(_run_single)(t) for t in tasks
        )
    except ImportError:
        logger.warning("joblib 미설치 — 순차 실행합니다")
        results = [_run_single(t) for t in tasks]

    elapsed = time.time() - t0
    logger.info("Monte Carlo 완료: %.1f초 (%d runs)", elapsed, total_runs)

    return results


def summarize_results(results: list[dict]) -> str:
    """Monte Carlo 결과 테이블 요약"""
    import pandas as pd

    if not results:
        return "No runs"
    df = pd.DataFrame(results)
    for col in ("route_efficiency", "conflict_resolution_rate"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="raise")
    if "sla_status" in df:
        for status in ("passed", "failed", "incomplete"):
            df[status] = (df["sla_status"] == status).astype(int)
    group_cols = ["drone_density", "area_size_km2", "failure_rate_pct",
                  "comms_loss_rate", "wind_speed_ms", "wind_direction_deg", "duration_s"]
    existing_cols = [c for c in group_cols if c in df.columns]

    if not existing_cols:
        return df.describe().to_string()

    agg_cols = {}
    for col, aggs in [
        ("collision_count", ["mean", "std", "max"]),
        ("near_miss_count", ["mean", "max"]),
        ("conflict_resolution_rate", ["mean", "count"]),
        ("route_efficiency", ["mean", "count"]),
        ("completed_legs", ["sum"]),
        ("passed", ["sum"]),
        ("failed", ["sum"]),
        ("incomplete", ["sum"]),
        ("total_flight_time_s", ["mean"]),
        ("total_distance_km", ["mean"]),
    ]:
        if col in df.columns:
            agg_cols[col] = aggs

    if not agg_cols:
        return df.describe().to_string()

    summary = df.groupby(existing_cols).agg(agg_cols).round(4)

    return summary.to_string(na_rep="N/A")
