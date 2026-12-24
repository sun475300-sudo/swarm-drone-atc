"""공역 시간대 예약과 충돌 판정 테스트."""


class TestAirspaceReservation:
    def _make(self):
        from simulation.airspace_reservation import AirspaceReservation
        return AirspaceReservation()

    def test_reserve(self):
        ar = self._make()
        rid = ar.reserve("d1", (1, 1), 0, 60)
        assert rid is not None

    def test_conflict_detection(self):
        ar = self._make()
        ar.reserve("d1", (1, 1), 0, 60)
        conflicts = ar.check_conflicts("d2", (1, 1), 30, 90)
        assert len(conflicts) == 1

    def test_no_conflict_different_sector(self):
        ar = self._make()
        ar.reserve("d1", (1, 1), 0, 60)
        conflicts = ar.check_conflicts("d2", (2, 2), 0, 60)
        assert len(conflicts) == 0

    def test_cancel(self):
        ar = self._make()
        rid = ar.reserve("d1", (1, 1), 0, 60)
        assert ar.cancel(rid) is True

    def test_priority_preemption(self):
        ar = self._make()
        ar.reserve("d1", (1, 1), 0, 60, priority=3)
        rid = ar.reserve("d2", (1, 1), 0, 60, priority=1)
        assert rid is not None  # higher priority preempts

    def test_cleanup_expired(self):
        ar = self._make()
        ar.reserve("d1", (1, 1), 0, 60)
        removed = ar.cleanup_expired(100)
        assert removed >= 1

    def test_summary(self):
        ar = self._make()
        ar.reserve("d1", (1, 1), 0, 60)
        s = ar.summary()
        assert s["active_reservations"] >= 1
