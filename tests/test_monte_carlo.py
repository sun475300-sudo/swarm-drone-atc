"""
Monte Carlo 파라미터 스윕 단위 테스트
"""
from __future__ import annotations

import pytest

from simulation.monte_carlo import _load_mc_config, _run_single, summarize_results

pytestmark = [pytest.mark.e2e, pytest.mark.slow]


class TestLoadConfig:
    def test_returns_dict(self):
        cfg = _load_mc_config()
        assert isinstance(cfg, dict)
        assert "master_seed" in cfg

    def test_has_quick_sweep(self):
        cfg = _load_mc_config()
        assert "quick_sweep" in cfg
        qs = cfg["quick_sweep"]
        assert "drone_density" in qs
        assert "n_per_config" in qs

    def test_has_full_sweep(self):
        cfg = _load_mc_config()
        assert "full_sweep" in cfg
        assert "drone_density" in cfg["full_sweep"]

    def test_acceptance_thresholds(self):
        cfg = _load_mc_config()
        th = cfg.get("acceptance_thresholds", {})
        assert th.get("conflict_resolution_rate_pct", 0) >= 99.0


class TestRunSingle:
    def test_returns_dict_with_required_keys(self):
        combo = {"drone_density": 50, "wind_speed_ms": 0,
                 "failure_rate_pct": 0, "comms_loss_rate": 0}
        result = _run_single((combo, 42))
        assert isinstance(result, dict)
        assert "collision_count" in result
        assert "near_miss_count" in result
        assert "conflict_resolution_rate" in result
        assert "route_efficiency" in result
        assert result["seed"] == 42

    def test_wind_override(self):
        combo = {"drone_density": 50, "wind_speed_ms": 10,
                 "failure_rate_pct": 0, "comms_loss_rate": 0}
        result = _run_single((combo, 99))
        assert result["seed"] == 99
        assert "collision_count" in result

    def test_failure_override(self):
        combo = {"drone_density": 50, "wind_speed_ms": 0,
                 "failure_rate_pct": 5, "comms_loss_rate": 0}
        result = _run_single((combo, 7))
        assert "collision_count" in result

    def test_comms_loss_override(self):
        combo = {"drone_density": 50, "wind_speed_ms": 0,
                 "failure_rate_pct": 0, "comms_loss_rate": 0.05}
        result = _run_single((combo, 11))
        assert "collision_count" in result


class TestSummarizeResults:
    def test_with_sample_data(self):
        rows = [
            {"drone_density": 50, "area_size_km2": 100,
             "failure_rate_pct": 0, "comms_loss_rate": 0, "wind_speed_ms": 0,
             "collision_count": 2, "near_miss_count": 5,
             "conflict_resolution_rate": 95.0, "route_efficiency": 1.05,
             "total_flight_time_s": 300, "total_distance_km": 10.0},
            {"drone_density": 50, "area_size_km2": 100,
             "failure_rate_pct": 0, "comms_loss_rate": 0, "wind_speed_ms": 0,
             "collision_count": 3, "near_miss_count": 7,
             "conflict_resolution_rate": 93.0, "route_efficiency": 1.08,
             "total_flight_time_s": 310, "total_distance_km": 11.0},
        ]
        text = summarize_results(rows)
        assert isinstance(text, str)
        assert len(text) > 0

    def test_empty_group_cols(self):
        rows = [{"collision_count": 1, "x": 2}]
        text = summarize_results(rows)
        assert isinstance(text, str)


def test_area_reaches_simulator_and_sla_is_not_fabricated(monkeypatch):
    from simulation.analytics import SimulationResult
    from simulation.simulator import SwarmSimulator

    seen = []

    def run(sim, duration_s):
        seen.append(sim.bounds_m)
        return SimulationResult(duration_s=duration_s, clearances_approved=10)

    monkeypatch.setattr(SwarmSimulator, "run", run)
    for area in (25, 100):
        row = _run_single(({"drone_density": 10, "area_size_km2": area, "duration_s": 60}, 42))
        assert row["completed_legs"] == 0
        assert row["route_efficiency"] is None
        assert row["conflict_resolution_rate"] is None
        assert row["sla_details"]["route_efficiency"] is None
        assert row["sla_pass"] is not True
        assert row["sla_status"] == "incomplete"
        assert "incomplete" in summarize_results([row])
    assert seen == [2500.0, 5000.0]


def test_short_run_uses_actual_warning_rate_and_distinct_sla_status(monkeypatch):
    from simulation.analytics import SimulationResult
    from simulation.simulator import SwarmSimulator

    result = SimulationResult(
        near_miss_count=1, completed_legs=0, duration_s=60, total_flight_time_s=3600,
        clearances_approved=50, conflicts_total=10,
    )
    monkeypatch.setattr(SwarmSimulator, "run", lambda self, duration_s: result)
    r = _run_single(({"drone_density": 50, "duration_s": 60}, 42))
    assert r["sla_status"] == "failed"
    assert r["sla_pass"] is False
    assert r["sla_details"]["near_miss_rate_per_100h"] is False
    assert r["sla_details"]["route_efficiency"] is None


@pytest.mark.parametrize("area", [0, -1, float("inf"), float("nan")])
def test_invalid_area_is_rejected_before_simulation(area, monkeypatch):
    from simulation.simulator import SwarmSimulator

    monkeypatch.setattr(SwarmSimulator, "run", lambda *a, **kw: pytest.fail("invalid area was accepted"))
    with pytest.raises(ValueError, match="area_size_km2"):
        _run_single(({"area_size_km2": area}, 42))


def test_landing_pads_stay_inside_geofence_for_small_airspace():
    from simulation.simulator import SwarmSimulator

    small = SwarmSimulator(seed=1, scenario_cfg={
        "drones": {"default_count": 5},
        "airspace": {"bounds_km": {"x": [-2.5, 2.5], "y": [-2.5, 2.5]}},
    })
    geofence = small.bounds_m * 0.9
    for pad in small.landing_pads.values():
        assert max(abs(pad[0]), abs(pad[1])) < geofence

    default = SwarmSimulator(seed=1, scenario_cfg={"drones": {"default_count": 5}})
    for name, pad in default.landing_pads.items():
        assert pad.tolist() == SwarmSimulator.LANDING_PADS[name].tolist()
