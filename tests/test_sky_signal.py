"""Keep the two README tables, the CLI and the offline simulation in agreement."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from examples.sky_signal import PRESETS, compare, render_html

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "a, b, overlap, late, signal",
    [(0, 10, 10, 0, "red"), (0, 25, 0, 10, "amber"), (20, 0, 0, 0, "green"),
     (15, 0, 0, 0, "green"), (5, 20, 5, 5, "red"), (30, 15, 0, 0, "green")],
)
def test_reservation_and_deadline_are_independent(a, b, overlap, late, signal):
    result = compare(a, b)
    assert result.overlap == overlap
    assert result.late == late
    assert result.accepted == (overlap == 0)
    assert result.signal == signal


def test_published_page_matches_the_offline_generator():
    assert (ROOT / "docs/sky-signal.html").read_text(encoding="utf-8") == render_html()


def test_offline_table_matches_every_selectable_time():
    page = render_html()
    data = json.loads(page.split('<script type="application/json" id="schedule">')[1].split("</script>")[0])
    assert len(data) == 90
    for a in range(0, 41, 5):
        for b in range(0, 46, 5):
            row = data[f"{a}-{b}"]
            common = set(range(a, a + 20)) & set(range(b, b + 15))
            assert row["overlap"] == len(common)
            assert row["accepted"] == (not common)
            assert row["late"] == max(0, b + 15 - 30)
            assert row["signal"] == ("red" if common else "amber" if b > 15 else "green")


@pytest.mark.parametrize("name", ["README.md", "README.en.md"])
def test_readme_plans_match_executable_example(name):
    readme = (ROOT / name).read_text(encoding="utf-8")
    assert "python -m examples.sky_signal" in readme
    for a, b in PRESETS:
        plan = compare(a, b)
        row = next(line for line in readme.splitlines() if plan.inspection in line and plan.filming in line)
        assert plan.signal in row.lower()
        assert f"| {plan.overlap}" in row
        if plan.late:
            assert f"| {plan.late}" in row
