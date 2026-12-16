"""Compare two fictional bookings with the same priority. No web server required."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from simulation.airspace_reservation import AirspaceReservation

# All times are minutes after 09:00. The book itself expects seconds.
INSPECTION = 20
FILMING = 15
DEADLINE = 30
PRESETS = ((0, 10), (0, 25), (20, 0))
SECTOR = (2, 3)


@dataclass(frozen=True)
class Plan:
    inspection: str
    filming: str
    overlap: int
    accepted: bool
    late: int

    @property
    def signal(self) -> Literal["red", "amber", "green"]:
        """The colour describes a schedule, never flight clearance."""
        if not self.accepted:
            return "red"
        return "amber" if self.late else "green"


def _clock(minutes: int) -> str:
    hours, remainder = divmod(minutes, 60)
    return f"{9 + hours:02d}:{remainder:02d}"


def compare(a: int, b: int) -> Plan:
    """Register A first, then evaluate B, including lateness even if B is rejected."""
    end_a, end_b = a + INSPECTION, b + FILMING
    if min(a, b) < 0 or max(end_a, end_b) > 60:
        raise ValueError("Both proposed windows must fit between 09:00 and 10:00")
    book = AirspaceReservation()
    book.reserve("A", SECTOR, a * 60, end_a * 60)
    accepted = book.reserve("B", SECTOR, b * 60, end_b * 60) is not None
    return Plan(
        inspection=f"{_clock(a)}–{_clock(end_a)}",
        filming=f"{_clock(b)}–{_clock(end_b)}",
        overlap=max(0, min(end_a, end_b) - max(a, b)),
        accepted=accepted,
        late=max(0, end_b - DEADLINE),
    )


def render_html() -> str:
    """Precompute every five-minute choice so the local page needs no API."""
    template = Path(__file__).with_suffix(".html.in").read_text(encoding="utf-8")
    plans = {}
    for a in range(0, 61 - INSPECTION, 5):
        for b in range(0, 61 - FILMING, 5):
            plan = compare(a, b)
            plans[f"{a}-{b}"] = {**asdict(plan), "signal": plan.signal}
    return template.replace("{{SCHEDULE}}", json.dumps(plans, ensure_ascii=False)).replace(
        "{{PRESETS}}", json.dumps(PRESETS)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, help="Write a self-contained schedule comparison page")
    args = parser.parse_args()
    print("Signal  Inspection   Filming      Overlap  B booking  B late")
    for a, b in PRESETS:
        plan = compare(a, b)
        booking = "accepted" if plan.accepted else "rejected"
        # Keep terminal output ASCII even on legacy Windows consoles.
        slots = f"{plan.inspection}  {plan.filming}".replace("–", "-")
        print(f"{plan.signal.upper():7} {slots}  {plan.overlap:>2} min   {booking}   {plan.late:>2} min")
    if args.html:
        args.html.parent.mkdir(parents=True, exist_ok=True)
        args.html.write_text(render_html(), encoding="utf-8", newline="\n")
        print(args.html.resolve().as_uri())


if __name__ == "__main__":
    main()
