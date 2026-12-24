"""대시보드 실시간 지표 수집기 테스트."""
import numpy as np


class TestMetricsCollector:
    """MetricsCollector 시계열 수집 테스트"""

    def _make_collector(self):
        from visualization.metrics_stream import MetricsCollector
        return MetricsCollector(max_history=100)

    def _make_fake_drone(self, battery=80.0, phase_name="ENROUTE", active=True):
        """간이 드론 mock"""
        from src.airspace_control.agents.drone_state import DroneState, FlightPhase
        d = DroneState(
            drone_id="DR000",
            position=np.array([0.0, 0.0, 60.0]),
            velocity=np.array([10.0, 0.0, 0.0]),
            profile_name="COMMERCIAL_DELIVERY",
            flight_phase=FlightPhase[phase_name],
            battery_pct=battery,
        )
        return d

    def test_initial_empty(self):
        mc = self._make_collector()
        assert mc.latest is None
        assert mc.history_len() == 0

    def test_record_creates_snapshot(self):
        mc = self._make_collector()
        drones = [self._make_fake_drone(battery=75.0)]
        mc.record(t=1.0, drones=drones, conflicts=0, collisions=0,
                  near_misses=0, advisories=0)
        assert mc.history_len() == 1
        snap = mc.latest
        assert snap is not None
        assert snap.t == 1.0
        assert snap.avg_battery_pct == 75.0

    def test_battery_histogram(self):
        mc = self._make_collector()
        drones = [
            self._make_fake_drone(battery=5.0),
            self._make_fake_drone(battery=55.0),
            self._make_fake_drone(battery=95.0),
        ]
        mc.record(t=1.0, drones=drones, conflicts=0, collisions=0,
                  near_misses=0, advisories=0)
        hist = mc.battery_distribution()
        assert len(hist) == 10
        assert hist[0] == 1   # 0-10%
        assert hist[5] == 1   # 50-60%
        assert hist[9] == 1   # 90-100%

    def test_time_series(self):
        mc = self._make_collector()
        for i in range(5):
            drones = [self._make_fake_drone(battery=100.0 - i * 10)]
            mc.record(t=float(i), drones=drones, conflicts=i,
                      collisions=0, near_misses=0, advisories=0)
        ts, vals = mc.time_series("conflicts_cumulative")
        assert len(ts) == 5
        assert vals == [0, 1, 2, 3, 4]

    def test_energy_accumulates(self):
        mc = self._make_collector()
        drones = [self._make_fake_drone()]
        mc.record(t=1.0, drones=drones, conflicts=0, collisions=0,
                  near_misses=0, advisories=0, dt=0.1)
        mc.record(t=2.0, drones=drones, conflicts=0, collisions=0,
                  near_misses=0, advisories=0, dt=0.1)
        snap = mc.latest
        assert snap.total_energy_wh > 0

    def test_conflict_resolution_rate(self):
        mc = self._make_collector()
        drones = [self._make_fake_drone()]
        mc.record(t=1.0, drones=drones, conflicts=10, collisions=2,
                  near_misses=0, advisories=0)
        snap = mc.latest
        expected = (1.0 - 2 / 12) * 100
        assert abs(snap.conflict_resolution_rate - expected) < 0.01

    def test_max_history_limit(self):
        mc = self._make_collector()
        mc.max_history = 5
        mc._history = __import__("collections").deque(maxlen=5)
        drones = [self._make_fake_drone()]
        for i in range(10):
            mc.record(t=float(i), drones=drones, conflicts=0,
                      collisions=0, near_misses=0, advisories=0)
        assert mc.history_len() == 5

    def test_reset_clears(self):
        mc = self._make_collector()
        drones = [self._make_fake_drone()]
        mc.record(t=1.0, drones=drones, conflicts=0, collisions=0,
                  near_misses=0, advisories=0)
        mc.reset()
        assert mc.history_len() == 0
        assert mc.latest is None
