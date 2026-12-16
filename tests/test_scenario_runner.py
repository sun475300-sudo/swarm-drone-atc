"""
시나리오 실행기 단위 테스트
"""
from __future__ import annotations

import pytest

from simulation.scenario_runner import (
    _translate_scenario,
    list_scenarios,
    run_scenario,
)

pytestmark = pytest.mark.e2e


class TestListScenarios:
    def test_returns_list(self):
        scenarios = list_scenarios()
        assert isinstance(scenarios, list)
        assert len(scenarios) >= 7

    def test_includes_known_scenarios(self):
        scenarios = list_scenarios()
        for name in ["high_density", "weather_disturbance", "comms_loss",
                     "emergency_failure", "adversarial_intrusion"]:
            assert name in scenarios, f"{name} not found"


class TestTranslateScenario:
    def test_drone_count_from_base_traffic(self):
        raw = {"base_traffic": {"drone_count": 50}}
        cfg = _translate_scenario(raw)
        assert cfg["drones"]["default_count"] == 50

    def test_drone_count_direct(self):
        raw = {"drone_count": 100}
        cfg = _translate_scenario(raw)
        assert cfg["drones"]["default_count"] == 100

    def test_drone_count_base_drone_count(self):
        raw = {"base_drone_count": 80}
        cfg = _translate_scenario(raw)
        assert cfg["drones"]["default_count"] == 80

    def test_duration_seconds(self):
        raw = {"simulation_duration_s": 300}
        cfg = _translate_scenario(raw)
        assert cfg["_duration_s"] == 300.0

    def test_duration_minutes(self):
        raw = {"simulation_duration_min": 10}
        cfg = _translate_scenario(raw)
        assert cfg["_duration_s"] == 600.0

    def test_weather_passthrough(self):
        raw = {"weather": {"wind_models": [{"type": "constant"}]}}
        cfg = _translate_scenario(raw)
        assert "weather" in cfg
        assert cfg["weather"]["wind_models"][0]["type"] == "constant"

    def test_intrusion(self):
        raw = {"intrusion": {"count": 3}}
        cfg = _translate_scenario(raw)
        assert cfg["scenario"]["drones"]["n_rogue"] == 3

    def test_comms_loss(self):
        raw = {"comms_loss": {"trigger_time_range": [30, 300]}}
        cfg = _translate_scenario(raw)
        assert cfg["failure_injection"]["comms_loss_rate"] == 0.05

    def test_failure_injection(self):
        raw = {"failure_injection": {"failure_rate_pct": 5.0}}
        cfg = _translate_scenario(raw)
        assert cfg["failure_injection"]["drone_failure_rate"] == pytest.approx(0.05)

    def test_lost_link_protocol(self):
        raw = {"lost_link_protocol": {"hold_s": 30, "climb_alt_m": 80}}
        cfg = _translate_scenario(raw)
        assert cfg["lost_link_protocol"]["hold_s"] == 30

    def test_empty_returns_empty(self):
        cfg = _translate_scenario({})
        assert cfg == {}


class TestRunScenario:
    def test_run_high_density_single(self):
        results = run_scenario(
            "high_density",
            n_runs=1,
            seed=42,
            verbose=False,
            duration_override_s=2.0,
        )
        assert len(results) == 1
        assert "collision_count" in results[0]
        assert results[0]["scenario"] == "high_density"

    def test_run_nonexistent_raises(self):
        with pytest.raises(FileNotFoundError):
            run_scenario("nonexistent_scenario_xyz", n_runs=1, verbose=False)

    def test_run_multiple(self):
        results = run_scenario(
            "route_conflict",
            n_runs=2,
            seed=42,
            verbose=False,
            duration_override_s=2.0,
        )
        assert len(results) == 2
        # 다른 시드로 실행되므로 결과가 다를 수 있음
        assert all("collision_count" in r for r in results)


def test_reports_exclude_empty_samples_and_failed_runs(capsys):
    from simulation.analytics import SimulationResult
    from simulation.scenario_runner import _print_aggregate, _print_run

    empty = SimulationResult().to_dict()
    valid = SimulationResult(
        route_efficiency_mean=1.2, completed_legs=2, conflicts_total=4,
        conflict_resolution_rate_pct=90.0,
    ).to_dict()
    _print_run(1, 1, empty, 0.1)
    assert "eff=N/A" in capsys.readouterr().out
    _print_aggregate([empty, valid, {"collision_count": -1, "error": "stopped"}])
    summary = capsys.readouterr().out
    assert "mean=1.200" in summary and "mean=90.000" in summary
    assert "2/3" in summary
    assert empty["route_efficiency_mean"] == 1.0


def test_stored_and_normalized_reports_mask_neutral_defaults(tmp_path):
    import csv

    from simulation.analytics import SimulationResult
    from simulation.report_input_normalizer import normalize_scenario
    from simulation.result_store import ResultStore

    r = SimulationResult()
    store = ResultStore(str(tmp_path))
    path = store.save(r, tag="empty")
    assert store.load_json(path)["route_efficiency_mean"] is None
    assert "route_efficiency_mean" not in normalize_scenario(r)
    path = store.save(r, tag="empty", fmt="csv")
    with path.open(encoding="utf-8", newline="") as f:
        assert next(csv.DictReader(f))["route_efficiency_mean"] == ""
    assert "N/A" in store.compare(["empty"], ["conflict_resolution_rate_pct"])
    html = store.export_html_report(["empty", "A&B"]).read_text(encoding="utf-8")
    assert "N/A" in html and "A&amp;B" in html
    assert store.sensitivity_analysis("seed", "route_efficiency_mean") == ([], [])
