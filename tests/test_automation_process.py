"""automation.process — SLA 3단계 상태(passed/failed/incomplete) 집계 검증"""
from automation.process import _process_mc


def _row(status, details):
    return {
        "drone_density": 50,
        "wind_speed_ms": 0,
        "failure_rate_pct": 0,
        "sla_pass": status == "passed",
        "sla_status": status,
        "sla_details": details,
    }


def test_incomplete_runs_are_not_reported_as_sla_violations():
    raw = [
        _row("passed", {"near_miss_rate_per_100h": True}),
        _row("incomplete", {"near_miss_rate_per_100h": True, "emergency_response_p50_s": None}),
        _row("failed", {"near_miss_rate_per_100h": False, "emergency_response_p50_s": None}),
    ]
    out = _process_mc({"raw_results": raw}, {})
    assert len(out["sla_violations_sample"]) == 1
    assert out["sla_violations_sample"][0]["failed_checks"] == ["near_miss_rate_per_100h"]


def test_legacy_rows_without_sla_status_still_use_sla_pass():
    raw = [
        {"drone_density": 50, "sla_pass": False, "sla_details": {"route_efficiency": False}},
        {"drone_density": 50, "sla_pass": True, "sla_details": {"route_efficiency": True}},
    ]
    out = _process_mc({"raw_results": raw}, {})
    assert [v["failed_checks"] for v in out["sla_violations_sample"]] == [["route_efficiency"]]
