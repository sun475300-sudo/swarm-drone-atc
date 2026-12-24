"""대시보드 하위 시스템 결합 테스트."""
import numpy as np

from simulation.event_timeline import EventTimeline
from simulation.multi_controller import MultiControllerManager
from simulation.sla_monitor import SLAMonitor
from simulation.threat_assessment import ThreatAssessmentEngine, ThreatLevel


class TestThreatAssessmentExtended:
    """위협 평가 확장 테스트"""

    def test_battery_threat(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(low_battery_count=3)
        assert threats[0].threat_type == "BATTERY"
        assert threats[0].level == ThreatLevel.MEDIUM

    def test_battery_high(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(low_battery_count=5)
        assert threats[0].level == ThreatLevel.HIGH

    def test_comms_loss(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(comms_loss_count=2)
        assert threats[0].threat_type == "COMMS_LOSS"

    def test_evading_threat(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(evading_count=3)
        assert threats[0].threat_type == "EVADING"
        assert threats[0].level == ThreatLevel.MEDIUM

    def test_evading_high(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(evading_count=5)
        assert threats[0].level == ThreatLevel.HIGH

    def test_multi_threat_matrix_actions(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(collision_count=1, rogue_count=2, wind_speed=16)
        matrix = engine.priority_matrix(threats)
        actions = matrix["recommended_actions"]
        assert any("APF" in a for a in actions)
        assert any("침입" in a for a in actions)
        assert any("풍" in a or "WINDY" in a or "속도" in a for a in actions)

    def test_threat_by_level(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(collision_count=1, wind_speed=5)
        matrix = engine.priority_matrix(threats)
        by_level = matrix["threats_by_level"]
        assert "CRITICAL" in by_level
        assert "COLLISION" in by_level["CRITICAL"]

    def test_failure_medium(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(failure_count=1)
        assert threats[0].level == ThreatLevel.MEDIUM

    def test_failure_high(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(failure_count=3)
        assert threats[0].level == ThreatLevel.HIGH


class TestMultiControllerExtended:
    """다중 관제 구역 확장 테스트"""

    def test_handoff_counts(self):
        mgr = MultiControllerManager(bounds=1000, n_sectors=4)
        pos1 = np.array([-500, -500, 60])
        mgr.register_drone("D1", pos1)
        pos2 = np.array([500, 500, 60])
        mgr.update_drone_position("D1", pos2)
        assert mgr.total_handoffs == 1

    def test_density_calculation(self):
        mgr = MultiControllerManager(bounds=1000, n_sectors=4)
        for i in range(10):
            mgr.register_drone(f"D{i}", np.array([-500, -500, 60]))
        stats = mgr.sector_stats()
        # 하나의 섹터에 10기 집중
        densities = [s["density"] for s in stats.values()]
        assert max(densities) > 0

    def test_outside_bounds(self):
        mgr = MultiControllerManager(bounds=1000, n_sectors=4)
        sid = mgr.assign_sector(np.array([5000, 5000, 60]))
        assert sid is None

    def test_global_stats(self):
        mgr = MultiControllerManager(bounds=1000, n_sectors=4)
        mgr.register_drone("D1", np.array([0, 0, 60]))
        gs = mgr.global_stats()
        assert gs["total_drones"] == 1
        assert gs["total_sectors"] == 4


class TestSLAMonitorExtended:
    """SLA 모니터 확장 테스트"""

    def test_multiple_violations(self):
        mon = SLAMonitor()
        viols = mon.check(collision_count=5, conflict_resolution_rate_pct=80.0)
        assert len(viols) >= 2

    def test_custom_threshold(self):
        from simulation.sla_monitor import SLAThreshold
        custom = [SLAThreshold(
            name="test_metric",
            metric="custom_val",
            max_value=10.0,
            severity="WARNING",
        )]
        mon = SLAMonitor(thresholds=custom)
        viols = mon.check(custom_val=15.0)
        assert len(viols) == 1
        assert viols[0].threshold_name == "test_metric"

    def test_auto_tune(self):
        mon = SLAMonitor()
        viols = mon.check(collision_rate=0.5)
        if viols:
            suggestions = mon.auto_tune(viols)
            assert isinstance(suggestions, list)


class TestEventTimelineExtended:
    """이벤트 타임라인 확장 테스트"""

    def test_severity_filter(self):
        tl = EventTimeline()
        tl.add("COLLISION", t=10, severity="CRITICAL")
        tl.add("ADVISORY", t=15, severity="INFO")
        critical = tl.query(severity="CRITICAL")
        assert len(critical) == 1
        assert critical[0].severity == "CRITICAL"

    def test_multiple_types(self):
        tl = EventTimeline()
        tl.add("COLLISION", t=10)
        tl.add("EVADING", t=15)
        tl.add("NFZ_VIOLATION", t=20)
        all_events = tl.query()
        assert len(all_events) == 3

    def test_event_types(self):
        tl = EventTimeline()
        tl.add("A", t=1)
        tl.add("B", t=2)
        tl.add("A", t=3)
        types = tl.event_types()
        assert set(types) == {"A", "B"}

    def test_count_by_type(self):
        tl = EventTimeline()
        tl.add("A", t=1)
        tl.add("A", t=2)
        tl.add("B", t=3)
        counts = tl.count_by_type()
        assert counts["A"] == 2
        assert counts["B"] == 1


class TestVisualizationImports:
    """시각화 모듈 임포트 검증"""

    def test_simulator_3d_imports(self):
        import visualization.simulator_3d as sim3d
        assert hasattr(sim3d, 'build_figure')
        assert hasattr(sim3d, 'SimState')
        assert hasattr(sim3d, '_sector_overlay')
        assert hasattr(sim3d, '_threat_heatmap_overlay')

    def test_simstate_has_subsystems(self):
        from visualization.simulator_3d import SimState
        state = SimState()
        assert hasattr(state, 'threat_engine')
        assert hasattr(state, 'sector_mgr')
        assert hasattr(state, 'sla_monitor')
        assert hasattr(state, 'timeline')
        assert hasattr(state, 'tick_times_ms')

    def test_simstate_reset_clears_subsystems(self):
        from visualization.simulator_3d import SimState
        state = SimState()
        state.threat_engine.assess(collision_count=1)
        state.timeline.add("TEST", t=1.0)
        state.tick_times_ms.append(5.0)
        state.reset(10)
        assert state.threat_engine.history_len() == 0
        assert len(state.timeline._events) == 0
        assert len(state.tick_times_ms) == 0

    def test_build_figure_runs(self):
        from visualization.simulator_3d import SimState, build_figure
        state = SimState()
        state.reset(5)
        fig = build_figure(state)
        assert fig is not None
        assert len(fig.data) > 0
