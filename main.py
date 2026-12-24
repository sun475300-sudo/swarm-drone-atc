"""
SDACS — 군집드론 공역통제 자동화 시스템
메인 진입점

사용법:
    python main.py simulate              # 기본 시뮬레이션 1회 실행
    python main.py scenario --list       # 시나리오 목록
    python main.py scenario weather_disturbance --runs 3
    python main.py monte-carlo --mode quick
    python main.py visualize             # 3D 대시보드 실행
    python main.py visualize-3d          # Three.js 3D 시뮬레이터
    python main.py benchmark --scenario 01_corridor_crossing --method orca
    python main.py api                   # FastAPI 백엔드
"""
from __future__ import annotations

import argparse
import logging
import math
import os
import sys

# Windows CP949 인코딩 문제 방지
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def _setup_logging(level: str = "INFO"):
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s │ %(name)-20s │ %(levelname)-5s │ %(message)s",
        datefmt="%H:%M:%S",
    )


# ── simulate ─────────────────────────────────────────────────

def cmd_simulate(args: argparse.Namespace) -> None:
    """단일 SwarmSimulator 실행 후 KPI·이벤트·비행단계 요약 출력 (simulate 서브커맨드)"""
    _setup_logging(getattr(args, "log_level", "INFO"))
    import time as _time

    from simulation.simulator import SwarmSimulator

    duration = args.duration
    seed = args.seed
    drones = getattr(args, "drones", 100)
    from simulation.apf_engine import get_apf_backend_info
    backend = get_apf_backend_info()
    gpu_tag = f"🟢 GPU: {backend['gpu']}" if backend.get("gpu") else "⚪ CPU"
    print(f"\n🛸 시뮬레이션 시작: seed={seed}, drones={drones}, duration={duration}s [{gpu_tag}]\n")

    t0 = _time.monotonic()
    override = {"drones": {"default_count": drones}}
    sim = SwarmSimulator(seed=seed, scenario_cfg=override)
    result = sim.run(duration_s=duration)
    elapsed = _time.monotonic() - t0

    # KPI 요약 테이블
    print(result.summary_table())

    # 이벤트 타임라인 요약
    event_counts = sim.analytics.event_counts
    if event_counts:
        print("\n┌──────────────────────────────┬──────────────────┐")
        print("│ 이벤트 유형                  │ 발생 횟수        │")
        print("├──────────────────────────────┼──────────────────┤")
        for etype, cnt in sorted(event_counts.items(), key=lambda x: -x[1]):
            print(f"│ {etype:<28} │ {cnt:>16} │")
        print("└──────────────────────────────┴──────────────────┘")

    # 비행 단계별 최종 분포
    phase_counts: dict[str, int] = {}
    for d in sim._drones.values():
        name = d.flight_phase.name
        phase_counts[name] = phase_counts.get(name, 0) + 1

    print("\n┌──────────────────────────────┬──────────────────┐")
    print("│ 비행 단계                    │ 드론 수          │")
    print("├──────────────────────────────┼──────────────────┤")
    for phase, cnt in sorted(phase_counts.items(), key=lambda x: -x[1]):
        bar = "█" * min(cnt, 30)
        print(f"│ {phase:<28} │ {cnt:>5}  {bar:<10}│")
    print("└──────────────────────────────┴──────────────────┘")

    # 통신 버스 통계
    cs = sim.comm_bus.stats
    print(f"\n📡 통신: sent={cs['sent']}  delivered={cs['delivered']}  dropped={cs['dropped']}")

    print(f"\n✅ 시뮬레이션 완료 ({duration:.0f}s, {drones}기, 실행시간 {elapsed:.1f}s)\n")

    # KPI 결과 JSON 출력 (나이틀리 벤치마크 CI에서 사용)
    output_arg = getattr(args, "output", None)
    if output_arg:
        import json
        from pathlib import Path
        out_path = Path(output_arg)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result.to_report_dict(), f, indent=2, sort_keys=True, allow_nan=False)
        print(f"[simulate] wrote {out_path}")


# ── scenario ─────────────────────────────────────────────────

def cmd_scenario(args: argparse.Namespace) -> None:
    """명명된 시나리오를 n회 실행하고 집계 KPI를 출력 (--list 시 시나리오 목록만 표시)"""
    _setup_logging(getattr(args, "log_level", "INFO"))
    from simulation.analytics import report_values
    from simulation.scenario_runner import list_scenarios, run_scenario

    if args.list or not args.name:
        scenarios = list_scenarios()
        print()
        print("  ┌──────────────────────────┬────────────────────────────────────────────────┐")
        print("  │ 시나리오                  │ 설명                                           │")
        print("  ├──────────────────────────┼────────────────────────────────────────────────┤")
        for s in scenarios:
            if isinstance(s, dict):
                n = s.get("name", str(s))
                d = s.get("description", "")[:44]
            else:
                n = str(s)
                d = ""
            print(f"  │ {n:<24} │ {d:<46} │")
        print("  └──────────────────────────┴────────────────────────────────────────────────┘")
        print()
        return

    name = args.name
    runs = args.runs
    seed = args.seed
    duration_override_s = getattr(args, "duration", None)
    print(f"\n시나리오 [{name}] - {runs}회 실행 (seed={seed})\n")

    results = run_scenario(
        name,
        n_runs=runs,
        seed=seed,
        duration_override_s=duration_override_s,
        verbose=False,
    )

    results = [report_values(row) for row in results]
    for i, row in enumerate(results):
        print(f"-- Run #{i+1} --")
        for k, v in row.items():
            if k not in ("run_idx", "config_params"):
                print(f"  {k}: {v if v is not None else 'N/A'}")
        print()

    valid = [r for r in results if "error" not in r and r.get("collision_count", -1) >= 0]
    if runs > 1 and valid:
        import numpy as np
        print(f"==== 집계 결과 ({len(valid)}/{runs}) ====")
        for key in valid[0]:
            if key in ("seed", "run_idx"):
                continue
            vals = [r[key] for r in valid if isinstance(r.get(key), (int, float))]
            if vals:
                print(f"  {key}: mean={np.mean(vals):.3f}  std={np.std(vals):.3f}  n={len(vals)}")
    if len(valid) != runs:
        raise SystemExit(1)


# ── monte-carlo ──────────────────────────────────────────────

def cmd_monte_carlo(args: argparse.Namespace) -> None:
    """Monte Carlo 파라미터 스윕 (quick/full) 실행 후 설정별 집계 결과를 표로 출력"""
    _setup_logging(getattr(args, "log_level", "INFO"))
    from simulation.monte_carlo import run_monte_carlo, summarize_results

    mode = args.mode
    print(f"\n🎲 Monte Carlo [{mode}] 스윕 시작...\n")

    results = run_monte_carlo(mode=mode)

    print(f"\n총 {len(results)}회 실행 완료\n")
    print(summarize_results(results))
    print()


# ── visualize ────────────────────────────────────────────────

def _normalize_benchmark_method(method: str) -> str:
    """사용자 입력 메서드 이름을 내부 어댑터 키로 정규화 (예: 'hybrid' → 'sdacs_hybrid')"""
    return {
        "hybrid": "sdacs_hybrid",
    }.get(method, method)


def _load_benchmark_manifest(scenario_id: str) -> dict:
    """벤치마크 시나리오 매니페스트 YAML 로드 (benchmarks/scenarios/{id}/manifest.yaml)"""
    from pathlib import Path

    import yaml

    manifest_path = Path(__file__).parent / "benchmarks" / "scenarios" / scenario_id / "manifest.yaml"
    if not manifest_path.exists():
        raise FileNotFoundError(f"benchmark manifest not found: {manifest_path}")
    with open(manifest_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def cmd_benchmark(args: argparse.Namespace) -> None:
    """재현 가능한 벤치마크 셀 실행: 시나리오·메서드·시드 고정 → 메트릭(NMR/PE/RTF 등) JSON 출력"""
    _setup_logging(getattr(args, "log_level", "INFO"))

    import json
    import time
    from pathlib import Path

    from benchmarks.baselines._base import make_adapter
    from src.analytics.metrics import Evaluator, EvaluatorConfig
    from src.analytics.types import AirspaceCapacity, SimulationTrace

    scenario = args.scenario
    method = _normalize_benchmark_method(getattr(args, "method", "sdacs_hybrid"))
    seed = int(getattr(args, "seed", 0))
    hard_wall_s = float(getattr(args, "hard_wall_s", 120.0))
    quiet = bool(getattr(args, "quiet", False))

    manifest = _load_benchmark_manifest(scenario)
    if not quiet:
        print(f"[benchmark] scenario={scenario} method={method} seed={seed}")

    adapter = make_adapter(method, manifest, seed)
    t0 = time.perf_counter()
    trace = adapter.run(hard_wall_time_s=hard_wall_s)
    wall_time_s = time.perf_counter() - t0

    trace_dict = trace.to_dict()
    if float(trace_dict.get("wall_clock_seconds", 0.0) or 0.0) <= 0:
        trace_dict["wall_clock_seconds"] = wall_time_s
        trace = SimulationTrace.from_dict(trace_dict)

    airspace_cfg = manifest.get("airspace", {}) if isinstance(manifest, dict) else {}
    capacity_max_agents = airspace_cfg.get("capacity_max_agents")
    capacity = (
        AirspaceCapacity(max_agents=int(capacity_max_agents))
        if capacity_max_agents is not None
        else None
    )
    metrics = Evaluator(EvaluatorConfig(capacity=capacity)).evaluate(trace)

    result = {
        "scenario_id": scenario,
        "method": method,
        "seed": seed,
        "wall_time_s": wall_time_s,
        "agent_count": len(trace.agents),
        "tick_count": len(trace.tick_latencies_ms),
        "near_miss_rate": metrics["NMR"],
        "min_separation_m": metrics["MSD"],
        "path_efficiency": metrics["PE"],
        "makespan_s": metrics["MS_s"],
        "flowtime_s": metrics["FT_drone_s"],
        "airspace_utilization": metrics["AU"],
        "rid_compliance_rate": metrics["RID_CR"],
        "rtf": metrics["RTF"],
        "metrics": metrics,
    }

    output_arg = getattr(args, "output", None)
    out_path = Path(output_arg) if output_arg else Path("results") / scenario / method / f"seed{seed}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, sort_keys=True)

    if not quiet:
        print(f"[benchmark] wrote {out_path}")
        print(
            f"[benchmark] nmr={result['near_miss_rate']:.6g} "
            f"pe={result['path_efficiency']:.4f} "
            f"rtf={result['rtf']:.4f}"
        )


def cmd_visualize(args: argparse.Namespace) -> None:
    """Dash 3D 실시간 대시보드 실행 (별도 스레드에서 시뮬레이션, Plotly 렌더링)"""
    _setup_logging(getattr(args, "log_level", "INFO"))
    import threading

    from visualization.simulator_3d import SIM, _sim_loop, app

    port = getattr(args, "port", 8050)
    drones = getattr(args, "drones", 30)

    SIM.reset(drones)
    bg = threading.Thread(target=_sim_loop, args=(SIM,), daemon=True)
    bg.start()

    print(f"\n🛸 3D 실시간 대시보드 시작: http://127.0.0.1:{port}")
    print("  ▶ 시작 버튼을 눌러 시뮬레이션을 실행하세요.\n")
    app.run(debug=False, host=getattr(args, "host", "0.0.0.0"), port=port)


# ── visualize-3d ────────────────────────────────────────────

def cmd_visualize_3d(args: argparse.Namespace) -> None:
    """로컬 HTTP 서버로 Three.js 3D 시뮬레이터를 연다.

    시뮬레이터 HTML은 ES 모듈(`import * as THREE from 'three'`)을 사용한다.
    브라우저는 file://에서 모듈 import를 CORS 정책으로 차단하므로, 파일을 직접
    더블클릭하거나 file:// URL로 열면 3D가 렌더링되지 않는다(빈 화면 = '무반응').
    반드시 HTTP로 서빙해야 하므로 경량 로컬 서버를 띄운다.
    """
    import http.server
    import socketserver
    import threading
    import webbrowser
    from functools import partial
    from pathlib import Path

    root = Path(__file__).parent
    if not (root / "swarm_3d_simulator.html").exists():
        print("❌ swarm_3d_simulator.html 파일을 찾을 수 없습니다.")
        return

    start_port = int(getattr(args, "port", 0) or 8123)
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    httpd = None
    port = start_port
    for candidate in range(start_port, start_port + 20):
        try:
            httpd = socketserver.TCPServer(("127.0.0.1", candidate), handler)
            port = candidate
            break
        except OSError:
            continue
    if httpd is None:
        print(f"❌ 사용 가능한 포트를 찾지 못했습니다 ({start_port}-{start_port + 19}).")
        return

    url = f"http://127.0.0.1:{port}/swarm_3d_simulator.html"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    print(f"\n🌐 Three.js 3D 시뮬레이터: {url}")
    print("   브라우저가 자동으로 열립니다. 종료하려면 Ctrl+C 를 누르세요.\n")
    webbrowser.open(url)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        print("\n서버를 종료합니다.")
        httpd.shutdown()


def cmd_api(args: argparse.Namespace) -> None:
    """FastAPI 백엔드 서버 실행 (uvicorn, pip install .[api] 필요)"""
    _setup_logging(getattr(args, "log_level", "INFO"))
    try:
        from api.fastapi_server import run_dev_server
    except Exception as exc:
        raise RuntimeError(
            "API backend dependencies are not available. "
            "Install with `pip install .[api]` or install fastapi/uvicorn manually."
        ) from exc

    host = getattr(args, "host", "0.0.0.0")
    port = int(getattr(args, "port", 8000))
    log_level = str(getattr(args, "log_level", "info")).lower()
    print(f"\nSDACS API 시작: http://{host}:{port}\n")
    run_dev_server(host=host, port=port, log_level=log_level)


# ── main ─────────────────────────────────────────────────────

def main() -> None:
    """CLI 진입점: argparse 서브커맨드 파싱 후 해당 cmd_* 핸들러로 디스패치"""
    parser = argparse.ArgumentParser(
        prog="sdacs",
        description="군집드론 공역통제 자동화 시스템 (SDACS)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ── simulate ────────────────────────────────────────────────
    p_sim = sub.add_parser("simulate", help="단일 시뮬레이션 실행")
    p_sim.add_argument("--duration", type=float, default=600.0, help="시뮬레이션 시간 (초)")
    p_sim.add_argument("--seed",     type=int,   default=42, help="랜덤 시드")
    p_sim.add_argument("--drones",   type=int,   default=100, help="드론 수")
    p_sim.add_argument("--output",   default=None, help="KPI 결과를 기록할 JSON 경로")
    p_sim.add_argument("--log-level", default="INFO")

    # ── scenario ────────────────────────────────────────────────
    p_sc = sub.add_parser("scenario", help="명명된 시나리오 실행")
    p_sc.add_argument("name", nargs="?", help="시나리오 이름")
    p_sc.add_argument("--list",  "-l", action="store_true")
    p_sc.add_argument("--runs",  "-n", type=int, default=1, help="반복 횟수")
    p_sc.add_argument("--seed",        type=int, default=42, help="기본 시드")
    p_sc.add_argument("--duration",    type=float, default=None, help="override scenario duration in seconds")
    p_sc.add_argument("--log-level", default="INFO")

    # ── monte-carlo ─────────────────────────────────────────────
    p_mc = sub.add_parser("monte-carlo", help="Monte Carlo 파라미터 스윕")
    p_mc.add_argument("--mode",      default="quick", choices=["quick", "full"])
    p_mc.add_argument("--log-level", default="INFO")

    p_bench = sub.add_parser("benchmark", help="Reproducible benchmark cell runner")
    p_bench.add_argument("--scenario", required=True, help="benchmark scenario id, e.g. 01_corridor_crossing")
    p_bench.add_argument("--method", default="sdacs_hybrid", help="orca | vo | cbs | sdacs_hybrid")
    p_bench.add_argument("--seed", type=int, default=0, help="deterministic seed")
    p_bench.add_argument("--output", default=None, help="output JSON path")
    p_bench.add_argument("--hard-wall-s", type=float, default=120.0, help="per-run wall time ceiling")
    p_bench.add_argument("--quiet", action="store_true", help="suppress progress prints")
    p_bench.add_argument("--log-level", default="INFO")

    # ── visualize ───────────────────────────────────────────────
    p_vis = sub.add_parser("visualize", help="3D 대시보드 실행 (Dash/Plotly)")
    p_vis.add_argument("--host", default="0.0.0.0", help="대시보드 바인드 호스트")
    p_vis.add_argument("--port",     type=int,   default=8050, help="대시보드 포트")
    p_vis.add_argument("--drones",   type=int,   default=30, help="데모 드론 수")
    p_vis.add_argument("--log-level", default="INFO")

    # ── visualize-3d ─────────────────────────────────────────────
    sub.add_parser("visualize-3d", help="Three.js 3D 시뮬레이터 (브라우저)")

    # ── api ─────────────────────────────────────────────────────
    p_api = sub.add_parser("api", help="FastAPI 백엔드 실행")
    p_api.add_argument("--host", default="0.0.0.0", help="API 바인드 호스트")
    p_api.add_argument("--port", type=int, default=8000, help="API 포트")
    p_api.add_argument("--log-level", default="INFO")

    args = parser.parse_args()
    if args.command in ("simulate", "scenario"):
        if args.duration is not None and (not math.isfinite(args.duration) or args.duration <= 0):
            parser.error("--duration must be finite and positive")
        if getattr(args, "drones", 1) < 1 or getattr(args, "runs", 1) < 1:
            parser.error("--drones and --runs must be positive")

    dispatch = {
        "simulate":      cmd_simulate,
        "scenario":      cmd_scenario,
        "monte-carlo":   cmd_monte_carlo,
        "benchmark":     cmd_benchmark,
        "visualize":     cmd_visualize,
        "visualize-3d":  cmd_visualize_3d,
        "api":           cmd_api,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
