"""The reference must cover every pair, including bookings rejected earlier."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

from examples.check_schedule import evaluate, load_schedule, main

FIXTURES = Path(__file__).resolve().parents[1] / "docs" / "validation"
SCHEDULE = FIXTURES / "sample-schedule.csv"
REFERENCE = FIXTURES / "sample-reference.csv"


def test_sample_covers_every_pair_without_losing_rejected_requests(tmp_path):
    target = tmp_path / "pairs.csv"
    counts = evaluate(load_schedule(SCHEDULE), REFERENCE, target)
    assert counts == {"TP": 6, "TN": 39}
    with target.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 45
    assert {(r["first"], r["second"]) for r in rows if r["observed"] == "1"} == {
        ("A01", "A02"), ("A01", "A08"), ("A02", "A03"),
        ("A02", "A08"), ("A05", "A06"), ("A09", "A10"),
    }


def test_blind_template_contains_no_predictions_and_cannot_be_overwritten(tmp_path):
    worksheet = tmp_path / "private" / "blind.csv"
    slots = load_schedule(SCHEDULE)
    assert not evaluate(slots, None, worksheet)
    contents = worksheet.read_text(encoding="utf-8").splitlines()
    assert contents[0] == "first,second,expected"
    assert len(contents) == 46 and all(row.endswith(",") for row in contents[1:])
    with pytest.raises(FileExistsError):
        evaluate(slots, REFERENCE, worksheet)
    with pytest.raises(ValueError):
        evaluate(slots, worksheet, tmp_path / "empty.csv")


def test_disagreements_are_reported_even_if_the_pair_order_is_reversed(tmp_path, monkeypatch, capsys):
    ref = tmp_path / "changed.csv"
    output = tmp_path / "comparison.csv"
    data = REFERENCE.read_text(encoding="utf-8")
    data = data.replace("A01,A02,1", "A02,A01,0").replace("A01,A03,0", "A01,A03,1")
    ref.write_text(data, encoding="utf-8-sig")
    monkeypatch.setattr(sys, "argv", ["check", str(SCHEDULE), "--reference", str(ref), "--output", str(output)])
    assert main() == 1
    assert "TP=5 FP=1 FN=1 TN=38" in capsys.readouterr().out
    assert "A01,A02,0,1,FP" in output.read_text(encoding="utf-8")


@pytest.mark.parametrize("replacement", ["A01,A01,1", "A03,A01,1", "A02,B00,0", "A01,A02,2", "A01,A02", None])
def test_incomplete_or_ambiguous_reviews_never_create_a_report(tmp_path, replacement):
    ref = tmp_path / "bad.csv"
    output = tmp_path / "output.csv"
    source = REFERENCE.read_text(encoding="utf-8").splitlines()
    source[1:2] = [replacement] if replacement else []
    ref.write_text("\n".join(source), encoding="utf-8")
    with pytest.raises(ValueError):
        evaluate(load_schedule(SCHEDULE), ref, output)
    assert not output.exists()


@pytest.mark.parametrize("replacement", [
    "A02,0,0,0,20,10,30", "=bad,0,0,0,20,10,30", "A01,0,0,20,20,10,30",
    "A01,0,0,0,nan,10,30", "A01,0,0,0,20,30,10", "A01,0,0,0,1441,10,30",
])
def test_invalid_schedule_is_rejected(tmp_path, replacement):
    source = SCHEDULE.read_text(encoding="utf-8").splitlines()
    source[1] = replacement
    path = tmp_path / "invalid.csv"
    path.write_text("\n".join(source), encoding="utf-8")
    with pytest.raises(ValueError):
        load_schedule(path)
