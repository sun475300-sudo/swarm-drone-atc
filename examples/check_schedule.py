"""Compare anonymized schedule pairs against an independent, blinded CSV review.

One synthetic aircraft per ID, one shared time origin, whole minutes and metres.
This is an offline comparison, not a flight approval or a live dispatch service.
"""
from __future__ import annotations

import argparse
import csv
import re
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from simulation.airspace_reservation import AirspaceReservation

SCHEDULE = ("aircraft_id", "sector_x", "sector_y", "start_min", "end_min", "low_m", "high_m")
REVIEW = ("first", "second", "expected")
RESULT = {("1", "1"): "TP", ("0", "1"): "FP", ("1", "0"): "FN", ("0", "0"): "TN"}


@dataclass(frozen=True)
class Slot:
    code: str
    sector: tuple[int, int]
    start: int
    end: int
    band: tuple[int, int]


def read_rows(path: Path, header: tuple[str, ...]):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        if next(reader, None) != list(header):
            raise ValueError(f"Header must be {','.join(header)}")
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f"Invalid column count on line {reader.line_num}")
            yield reader.line_num, row


def load_schedule(path: Path) -> list[Slot]:
    slots: list[Slot] = []
    codes: set[str] = set()
    for line, (code, *fields) in read_rows(path, SCHEDULE):
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]{0,15}", code) or code in codes:
            raise ValueError(f"Expected a unique anonymous aircraft code on line {line}")
        if not all(re.fullmatch(r"-?[0-9]+", field) for field in fields):
            raise ValueError(f"Expected integer coordinates, times and heights on line {line}")
        x, y, start, end, low, high = map(int, fields)
        if not 0 <= start < end <= 1440 or not 0 <= low < high:
            raise ValueError(f"Invalid time or height interval on line {line}")
        codes.add(code)
        slots.append(Slot(code, (x, y), start * 60, end * 60, (low, high)))
    if len(slots) < 2:
        raise ValueError("Provide at least two independent aircraft")
    return slots


def load_reference(path: Path, slots: list[Slot]) -> dict[tuple[str, str], str]:
    codes = {s.code for s in slots}
    labels: dict[tuple[str, str], str] = {}
    for line, (a, b, expected) in read_rows(path, REVIEW):
        if a not in codes or b not in codes or a == b or expected not in ("0", "1"):
            raise ValueError(f"Expected two known, distinct aircraft and a 0/1 label on line {line}")
        key = (min(a, b), max(a, b))
        if key in labels:
            raise ValueError(f"Duplicate pair on line {line}")
        labels[key] = expected
    count = len(codes) * (len(codes) - 1) // 2
    if len(labels) != count:
        raise ValueError(f"Expected {count} reviewed pairs, got {len(labels)}")
    return labels


def overlaps(a: Slot, b: Slot) -> bool:
    # A rejected reservation cannot disappear from subsequent comparisons.
    book = AirspaceReservation()
    book.reserve(a.code, a.sector, a.start, a.end, a.band)
    return bool(book.check_conflicts(b.code, b.sector, b.start, b.end, b.band))


def evaluate(slots: list[Slot], reference: Path | None, output: Path) -> Counter[str]:
    labels = load_reference(reference, slots) if reference else None
    counts: Counter[str] = Counter()
    output.parent.mkdir(parents=True, exist_ok=True)
    # Never overwrite inputs, prior results or a reviewer’s completed worksheet.
    with output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(REVIEW if labels is None else (*REVIEW, "observed", "result"))
        for a, b in combinations(slots, 2):
            if labels is None:
                writer.writerow((a.code, b.code, ""))
                continue
            expected = labels[min(a.code, b.code), max(a.code, b.code)]
            observed = "1" if overlaps(a, b) else "0"
            result = RESULT[expected, observed]
            counts[result] += 1
            writer.writerow((a.code, b.code, expected, observed, result))
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schedule", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--template", action="store_true", help="Write a blind review worksheet")
    group.add_argument("--reference", type=Path, help="CSV with an independent 0/1 label for each pair")
    parser.add_argument("--output", required=True, type=Path, help="New CSV path")
    args = parser.parse_args()
    try:
        slots = load_schedule(args.schedule)
        counts = evaluate(slots, args.reference, args.output)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print(f"Aircraft={len(slots)} pairs={len(slots) * (len(slots) - 1) // 2}")
    if args.reference:
        print(" ".join(f"{label}={counts[label]}" for label in RESULT.values()))
    return int(bool(counts["FP"] or counts["FN"]))


if __name__ == "__main__":
    raise SystemExit(main())
