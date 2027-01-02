"""All baseline adapters must satisfy the BaselineAdapter Protocol contract.

Smoke test, not a correctness test — just confirms each adapter runs end-to-end
on a small scenario without raising and produces a populated SimulationTrace.
"""
from __future__ import annotations

from importlib.util import find_spec

import pytest

from benchmarks.baselines._base import BaselineAdapter, make_adapter
from src.analytics.metrics import Evaluator
from src.analytics.types import SimulationTrace

_TINY_MANIFEST = {
    "id": "tiny_smoke",
    "duration_seconds": 10.0,
    "dt_seconds": 1.0,
    "airspace": {"bounds_m": {"x": [0, 100], "y": [0, 100], "z": [50, 100]}},
    "agents": {
        "count": 4,
        "kinematics": {"max_speed_m_s": 10.0, "max_accel_m_s2": 5.0, "turn_rate_deg_s": 30.0},
        "spawn_pattern": "two_streams",
    },
}


# 회피 계산이 없는 방법은 자기 이름으로 결과를 내지 않는다.
_NOT_IMPLEMENTED = set() if find_spec("pyrvo") else {"orca"}


@pytest.mark.parametrize("method", ["orca", "vo", "cbs", "sdacs_hybrid", "sdacs"])
def test_adapter_runs_and_returns_trace(method):
    adapter = make_adapter(method, _TINY_MANIFEST, seed=0)
    assert isinstance(adapter, BaselineAdapter), \
        f"{method} adapter does not satisfy BaselineAdapter Protocol"

    trace = adapter.run(hard_wall_time_s=5.0)
    assert isinstance(trace, SimulationTrace)
    assert trace.method == ("straight_line" if method in _NOT_IMPLEMENTED else method)
    assert len(trace.agents) == _TINY_MANIFEST["agents"]["count"]
    # Every agent should have at least one position recorded
    assert all(len(a.positions) >= 1 for a in trace.agents)


@pytest.mark.parametrize("method", ["orca", "vo", "cbs", "sdacs_hybrid", "sdacs"])
def test_evaluator_consumes_trace(method):
    adapter = make_adapter(method, _TINY_MANIFEST, seed=0)
    trace = adapter.run(hard_wall_time_s=5.0)
    result = Evaluator().evaluate(trace)
    expected_keys = {"NMR", "MSD", "PE", "MS_s", "RTF"}
    assert expected_keys.issubset(set(result.keys()))
    # MSD should be a real number (or +inf if the adapter never put two
    # agents in proximity)
    assert isinstance(result["MSD"], float)


# 두 줄이 같은 고도에서 정면으로 마주 본다. 피하지 않으면 정확히 부딪힌다.
_HEAD_ON = {
    **_TINY_MANIFEST,
    "duration_seconds": 180.0,
    "airspace": {"bounds_m": {"x": [0, 1000], "y": [0, 1000], "z": [50, 200]}},
    "agents": {**_TINY_MANIFEST["agents"], "kinematics": {"max_speed_m_s": 15.0}},
}


@pytest.mark.parametrize("method", ["orca", "cbs", "sdacs"])
def test_head_on_drones_avoid_each_other_and_arrive(method):
    if method in _NOT_IMPLEMENTED:
        pytest.skip("pyrvo is not installed")

    trace = make_adapter(method, _HEAD_ON, seed=0).run()

    assert all(a.goal_reached_at_s is not None for a in trace.agents)
    assert Evaluator().evaluate(trace)["MSD"] >= 5.0


def test_cbs_without_a_plan_is_not_reported_as_cbs():
    # 한 칸(10 m)보다 좁은 공역에서는 네 대가 같은 칸에서 출발한다.
    crowded = {**_TINY_MANIFEST, "airspace": {"bounds_m": {"x": [0, 4], "y": [0, 4], "z": [50, 54]}}}

    trace = make_adapter("cbs", crowded, seed=0).run()

    assert trace.method == "no_plan"
    assert all(a.goal_reached_at_s is None for a in trace.agents)


def test_sdacs_runs_the_real_controller(monkeypatch):
    # 관제 권고가 나가지 않으면 정면으로 마주 본 드론이 그대로 부딪힌다.
    from src.airspace_control.controller.airspace_controller import AirspaceController

    monkeypatch.setattr(AirspaceController, "_scan_conflicts", lambda *_: None)
    trace = make_adapter("sdacs", _HEAD_ON, seed=0).run()

    assert Evaluator().evaluate(trace)["MSD"] < 5.0


def test_unfinished_sdacs_run_is_not_reported_as_sdacs():
    trace = make_adapter("sdacs", _HEAD_ON, seed=0).run(hard_wall_time_s=0.0)

    assert trace.method == "timed_out"
