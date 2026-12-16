"""The reservation book uses half-open intervals and never evicts an active slot."""
from __future__ import annotations

import math

import pytest

from simulation.airspace_reservation import AirspaceReservation

ZONE = (2, 3)


def test_exact_handover_has_one_owner_and_can_be_cleaned_up() -> None:
    book = AirspaceReservation()
    assert book.reserve("inspection", ZONE, 0, 900)
    assert book.reserve("filming", ZONE, 900, 1800)
    assert [r.drone_id for r in book.active_reservations(900)] == ["filming"]
    assert book.cleanup_expired(900) == 1
    assert book.active_reservations(1800) == []


@pytest.mark.parametrize("low, high", [(1, 1), (5, 1), (math.nan, 9), (0, math.inf)])
def test_invalid_window_cannot_displace_a_booking(low: float, high: float) -> None:
    book = AirspaceReservation()
    original = book.reserve("A", ZONE, 0, 20)
    with pytest.raises(ValueError):
        book.reserve("B", ZONE, low, high, priority=1)
    with pytest.raises(ValueError):
        book.check_conflicts("B", ZONE, 0, 5, altitude_band=(low, high))
    assert [r.reservation_id for r in book.active_reservations()] == [original]


def test_full_book_rejects_new_slot_instead_of_losing_either_booking() -> None:
    book = AirspaceReservation(max_reservations=1)
    original = book.reserve("A", ZONE, 20, 40)
    assert book.reserve("B", ZONE, 0, 10) is None
    assert book.reserve("C", ZONE, 40, 55) is None
    assert [r.reservation_id for r in book.active_reservations()] == [original]
    assert original is not None and book.cancel(original)
    new = book.reserve("B", ZONE, 0, 10)
    assert new and [r.reservation_id for r in book.active_reservations()] == [new]


def test_preemption_is_all_or_nothing_even_at_capacity() -> None:
    book = AirspaceReservation(max_reservations=2)
    a = book.reserve("A", ZONE, 0, 10, priority=4)
    b = book.reserve("B", ZONE, 10, 20, priority=2)
    assert book.reserve("C", ZONE, 5, 15, priority=3) is None
    assert [r.reservation_id for r in book.active_reservations()] == [a, b]
    c = book.reserve("C", ZONE, 5, 15, priority=1)
    assert c and [r.reservation_id for r in book.active_reservations()] == [c]


def test_touching_altitudes_and_other_sectors_are_independent() -> None:
    book = AirspaceReservation()
    assert book.reserve("A", ZONE, 0, 60, altitude_band=(0, 30))
    assert book.reserve("B", ZONE, 0, 60, altitude_band=(30, 50))
    assert book.reserve("C", (1, 2), 0, 60)
    assert book.check_conflicts("A", ZONE, 0, 60, (0, 30)) == []
