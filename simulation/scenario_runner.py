"""
시나리오 실행기
==============
config/scenario_params/*.yaml 의 명명된 시나리오를 SwarmSimulator에 연결해
단일 실행 또는 반복 실행(n_runs)을 수행하고 결과를 출력한다.

CLI:
    python simulation/scenario_runner.py --scenario weather_disturbance
    python simulation/scenario_runner.py --scenario adversarial_intrusion --runs 5
    python simulation/scenario_runner.py --list
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import time
from pathlib import Path

# Windows cp949 터미널 한글 깨짐 방지
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf-8-sig"):
    import io as _io
    sys.stdout = _io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = _io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
from typing import Any

import numpy as np
import yaml

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from simulation.analytics import report_values

logger = logging.getLogger(__name__)

# 시나리오 파일 디렉터리
_SCENARIO_DIR = Path(_ROOT) / "config" / "scenario_params"
_SIM_CONFIG   = str(Path(_ROOT) / "config" / "default_simulation.yaml")


# ── 시나리오 YAML → simulator 오버라이드 변환 ─────────────────────────────

# 시나리오 파일에 쓸 수 있는 항목. 값이 None이 아니면 그 아래 항목 이름까지 확인한다
_SETTINGS: dict[str, set[str] | None] = {
    "scenario": None, "description": None, "success_criteria": None,
    "drone_count": None, "base_drone_count": None, "base_traffic": {"drone_count"},
    "simulation_duration_s": None, "simulation_duration_min": None,
    "area_km2": None, "arrival_rate_per_min": None, "drone_profile_distribution": None, "plan_routes": None,
    "weather": {"wind_models"},
    "separation_standards": None,
    "intrusion": {"count", "start_time_min"},
    "comms_loss": {"trigger_time_range", "affected_drone_count_range", "duration_range_s"},
    "lost_link_protocol": {"phase1_loiter_s", "phase2_rtl_altitude_m"},
    "failure_injection": {"start_time_min", "end_time_min", "failure_rate_pct", "failure_types"},
    "encounters": {"geometries", "time_to_meeting_s", "position_noise_m"},
}


def _reject_unknown_settings(raw: dict[str, Any]) -> None:
    """아무 효과 없이 무시될 항목이 있으면 실행하지 않는다."""
    unknown = [key for key in raw if key not in _SETTINGS]
    for key, allowed in _SETTINGS.items():
        if allowed is not None and key in raw:
            unknown += [f"{key}.{sub}" for sub in raw[key] if sub not in allowed]
    if unknown:
        raise ValueError(f"지원하지 않는 시나리오 항목: {', '.join(unknown)}")


def square_airspace(area_km2: float) -> dict[str, Any]:
    """면적이 주어진 정사각형 공역의 airspace 설정."""
    if not math.isfinite(area_km2) or area_km2 <= 0:
        raise ValueError("area_km2 must be finite and positive")
    half_side_km = math.sqrt(area_km2) / 2
    return {"area_km2": area_km2, "bounds_km": {axis: [-half_side_km, half_side_km] for axis in ("x", "y")}}


def _translate_scenario(raw: dict[str, Any]) -> dict[str, Any]:
    """
    scenario_params YAML 형식 → SwarmSimulator scenario_cfg 형식으로 변환.
    """
    _reject_unknown_settings(raw)
    cfg: dict[str, Any] = {}
    drones: dict[str, Any] = {}

    # 드론 수와 교통량
    count = (raw.get("drone_count")
             or raw.get("base_drone_count")
             or raw.get("base_traffic", {}).get("drone_count"))
    if count is not None:
        drones["default_count"] = int(count)
    if "arrival_rate_per_min" in raw:
        drones["arrival_rate_per_min"] = float(raw["arrival_rate_per_min"])
    if "drone_profile_distribution" in raw:
        drones["profile_weights"] = raw["drone_profile_distribution"]
    if drones:
        cfg["drones"] = drones
    if "area_km2" in raw:
        cfg["airspace"] = square_airspace(float(raw["area_km2"]))
    if "plan_routes" in raw:
        cfg["controller"] = {"plan_routes": bool(raw["plan_routes"])}

    # 시뮬레이션 시간
    dur_s = raw.get("simulation_duration_s")
    dur_m = raw.get("simulation_duration_min")
    if dur_s is None and dur_m is not None:
        dur_s = float(dur_m) * 60.0
    if dur_s is not None:
        cfg["_duration_s"] = float(dur_s)

    # 침입 드론
    intrusion = raw.get("intrusion")
    if intrusion:
        cfg["scenario"] = {"drones": {
            "n_rogue": int(intrusion.get("count", 1)),
            "rogue_start_s": float(intrusion.get("start_time_min", 0.0)) * 60.0,
        }}

    # 통신 두절
    failures: dict[str, Any] = {}
    comms = raw.get("comms_loss")
    if comms:
        failures["comms_outages"] = {
            "drone_count": comms["affected_drone_count_range"],
            "start_s": comms["trigger_time_range"],
            "duration_s": comms["duration_range_s"],
        }

    # 드론 장애. 비율은 구간 동안 고장 나는 비율이고, 구간이 없으면 분당 비율이다
    fi = raw.get("failure_injection")
    if fi:
        rate = float(fi.get("failure_rate_pct", 0.0)) / 100.0
        if "end_time_min" in fi:
            start_min, end_min = float(fi.get("start_time_min", 0.0)), float(fi["end_time_min"])
            if end_min <= start_min:
                raise ValueError("failure_injection.end_time_min must be later than start_time_min")
            rate /= end_min - start_min
            failures.update(start_s=start_min * 60.0, end_s=end_min * 60.0)
        failures["drone_failure_rate"] = rate
        if "failure_types" in fi:
            failures["failure_types"] = fi["failure_types"]
    if failures:
        cfg["failure_injection"] = failures

    # 바람, 통신 두절 절차, 분리 기준, 조우 배치는 시뮬레이터 설정과 형식이 같다
    for key in ("weather", "lost_link_protocol", "separation_standards", "encounters"):
        if raw.get(key):
            cfg[key] = raw[key]

    return cfg


def _load_scenario(name: str) -> dict[str, Any]:
    yaml_path = _SCENARIO_DIR / f"{name}.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"시나리오 파일 없음: {yaml_path}\n사용 가능: {list_scenarios()}")
    return yaml.safe_load(yaml_path.read_text(encoding="utf-8"))


def scenario_config(name: str) -> dict[str, Any]:
    """명명된 시나리오의 SwarmSimulator 설정 (실행 시간은 제외)."""
    cfg = _translate_scenario(_load_scenario(name))
    cfg.pop("_duration_s", None)
    return cfg


# ── 시나리오 목록 ─────────────────────────────────────────────────────────

def list_scenarios() -> list[str]:
    """``list_scenarios`` 동작을 수행한다."""
    return sorted(p.stem for p in _SCENARIO_DIR.glob("*.yaml"))


# ── 단일 시나리오 실행 ────────────────────────────────────────────────────

def run_scenario(
    scenario_name: str,
    n_runs: int = 1,
    seed: int = 42,
    verbose: bool = True,
    duration_override_s: float | None = None,
) -> list[dict[str, Any]]:
    """
    명명된 시나리오를 n_runs 회 실행하고 결과 dict 리스트를 반환한다.
    """
    from simulation.simulator import SwarmSimulator

    raw = _load_scenario(scenario_name)
    scenario_cfg = _translate_scenario(raw)
    configured_duration = scenario_cfg.pop("_duration_s", 600.0)
    criteria = raw.get("success_criteria", {})
    duration_s = float(configured_duration if duration_override_s is None else duration_override_s)
    if n_runs < 1 or not math.isfinite(duration_s) or duration_s <= 0:
        raise ValueError("runs and duration must be finite and positive")

    if verbose:
        print(f"\n{'='*60}")
        print(f"시나리오: {raw.get('scenario', scenario_name)}")
        print(f"  설명:   {raw.get('description', '')}")
        print(f"  실행:   {n_runs}회  |  시간: {duration_s}s  |  기본시드: {seed}")
        print(f"{'='*60}")

    results = []
    rng = np.random.default_rng(seed)

    for i in range(n_runs):
        run_seed = int(rng.integers(0, 2**31))
        t0 = time.monotonic()

        try:
            sim = SwarmSimulator(
                config_path=_SIM_CONFIG,
                scenario_cfg=scenario_cfg,
                seed=run_seed,
            )
            result = sim.run(duration_s=duration_s)
            row = result.to_dict()
            row["run_idx"]  = i
            row["scenario"] = scenario_name
            if criteria:
                row["acceptance"] = result.check_acceptance(criteria)
            elapsed = time.monotonic() - t0

            if verbose:
                _print_run(i + 1, n_runs, row, elapsed)

        except Exception as exc:
            logger.error("run %d failed: %s", i, exc)
            row = {"run_idx": i, "scenario": scenario_name,
                   "collision_count": -1, "error": str(exc)}
            if verbose:
                print(f"  run {i+1}/{n_runs}  오류: {exc}")

        results.append(row)

    if verbose and n_runs > 1:
        _print_aggregate(results)

    return results


# ── 출력 헬퍼 ────────────────────────────────────────────────────────────

def _print_run(idx: int, total: int, row: dict, elapsed: float) -> None:
    col = row.get("collision_count", "?")
    nm  = row.get("near_miss_count", "?")
    metrics = report_values(row)
    eff = metrics.get("route_efficiency_mean")
    res = metrics.get("conflict_resolution_rate_pct")
    efficiency = f"{eff:.3f}" if eff is not None else "N/A"
    ratio = f"{res:.1f}%" if res is not None else "N/A"
    print(f"  run {idx:>3}/{total}  "
          f"collision={col}  near_miss={nm}  "
          f"eff={efficiency}  non_collision_share={ratio}  "
          f"[{elapsed:.1f}s]")
    for name, passed in row.get("acceptance", {}).items():
        print(f"      {name}: {'판정 불가' if passed is None else '충족' if passed else '미달'}")


def _print_aggregate(results: list[dict]) -> None:
    import statistics

    valid = [report_values(r) for r in results if r.get("collision_count", -1) >= 0 and "error" not in r]
    if not valid:
        print("\n  유효한 결과 없음")
        return

    def _stat(key: str) -> str:
        vals = [r[key] for r in valid if r.get(key) is not None]
        if not vals:
            return "N/A"
        return f"mean={statistics.mean(vals):.3f}  max={max(vals):.3f}  n={len(vals)}"

    print(f"\n{'─'*60}")
    print(f"집계 ({len(valid)}/{len(results)} 성공)")
    print(f"  충돌:       {_stat('collision_count')}")
    print(f"  경로효율:   {_stat('route_efficiency_mean')}")
    print(f"  비충돌 기록 비율(%):  {_stat('conflict_resolution_rate_pct')}")
    print(f"{'─'*60}\n")


# ── CLI ──────────────────────────────────────────────────────────────────

def main() -> None:
    """``main`` 동작을 수행한다."""
    logging.basicConfig(level=logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="SDACS 시나리오 실행기")
    parser.add_argument("--scenario", "-s",
                        help="실행할 시나리오 이름 (파일명 확장자 제외)")
    parser.add_argument("--list",  "-l", action="store_true",
                        help="사용 가능한 시나리오 목록 출력")
    parser.add_argument("--runs",  "-n", type=int, default=1,
                        help="반복 실행 횟수 (기본: 1)")
    parser.add_argument("--seed",       type=int, default=42)
    parser.add_argument("--output",     default=None,
                        help="결과 JSON 저장 경로 (선택)")
    parser.add_argument("--duration",   type=float, default=None,
                        help="override scenario duration in seconds")
    parser.add_argument("--quiet", "-q", action="store_true")
    args = parser.parse_args()

    if args.runs < 1 or (args.duration is not None and (not math.isfinite(args.duration) or args.duration <= 0)):
        parser.error("runs and duration must be finite and positive")
    if args.list or not args.scenario:
        print("사용 가능한 시나리오:")
        for name in list_scenarios():
            desc = _load_scenario(name).get("description", "").replace("\u2014", "-")
            print(f"  {name:<35} {desc}")
        return

    results = run_scenario(
        scenario_name=args.scenario,
        n_runs=args.runs,
        seed=args.seed,
        verbose=not args.quiet,
        duration_override_s=args.duration,
    )

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump([report_values(r) for r in results], f, ensure_ascii=False, indent=2, allow_nan=False)
        print(f"결과 저장: {out}")
    if any("error" in row for row in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
