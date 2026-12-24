"""위협 평가 엔진 테스트."""
from simulation.threat_assessment import (
    Threat,
    ThreatAssessmentEngine,
    ThreatLevel,
)


class TestThreatAssessment:
    """위협 평가 엔진 테스트"""

    def test_no_threats(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess()
        assert threats == []

    def test_collision_critical(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(collision_count=1)
        assert len(threats) == 1
        assert threats[0].level == ThreatLevel.CRITICAL
        assert threats[0].threat_type == "COLLISION"

    def test_near_miss_medium(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(near_miss_count=3)
        assert threats[0].level == ThreatLevel.MEDIUM

    def test_near_miss_high(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(near_miss_count=5)
        assert threats[0].level == ThreatLevel.HIGH

    def test_rogue_high(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(rogue_count=1)
        assert threats[0].level == ThreatLevel.HIGH

    def test_rogue_critical(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(rogue_count=3)
        assert threats[0].level == ThreatLevel.CRITICAL

    def test_weather_levels(self):
        engine = ThreatAssessmentEngine()
        # LOW
        t1 = engine.assess(wind_speed=5.0)
        assert t1[0].level == ThreatLevel.LOW

        engine.clear()
        # MEDIUM
        t2 = engine.assess(wind_speed=12.0)
        assert t2[0].level == ThreatLevel.MEDIUM

        engine.clear()
        # HIGH
        t3 = engine.assess(wind_speed=16.0)
        assert t3[0].level == ThreatLevel.HIGH

        engine.clear()
        # CRITICAL
        t4 = engine.assess(wind_speed=25.0)
        assert t4[0].level == ThreatLevel.CRITICAL

    def test_nfz_violation_critical(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(nfz_violation_count=1)
        assert threats[0].level == ThreatLevel.CRITICAL
        assert threats[0].threat_type == "NFZ_VIOLATION"

    def test_multiple_threats_sorted(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(
            collision_count=1,
            near_miss_count=2,
            wind_speed=5.0,
        )
        scores = [t.score for t in threats]
        assert scores == sorted(scores, reverse=True)

    def test_priority_matrix_empty(self):
        engine = ThreatAssessmentEngine()
        matrix = engine.priority_matrix([])
        assert matrix["overall_level"] == ThreatLevel.LOW
        assert matrix["total_score"] == 0

    def test_priority_matrix_escalation(self):
        """3개 이상 HIGH → CRITICAL 에스컬레이션"""
        engine = ThreatAssessmentEngine()
        threats = engine.assess(
            near_miss_count=5,  # HIGH
            failure_count=3,    # HIGH
            comms_loss_count=5, # HIGH
        )
        matrix = engine.priority_matrix(threats)
        assert matrix["overall_level"] == ThreatLevel.CRITICAL

    def test_recommended_actions(self):
        engine = ThreatAssessmentEngine()
        threats = engine.assess(collision_count=1)
        matrix = engine.priority_matrix(threats)
        assert len(matrix["recommended_actions"]) > 0
        assert any("APF" in a for a in matrix["recommended_actions"])

    def test_threat_score(self):
        t = Threat(threat_type="COLLISION", level=ThreatLevel.CRITICAL)
        assert t.score == 100  # 4 * 25 + 0

    def test_threat_score_with_drones(self):
        t = Threat(
            threat_type="COLLISION",
            level=ThreatLevel.CRITICAL,
            source_ids=["d1", "d2", "d3"],
        )
        assert t.score == 115  # 100 + 15

    def test_overall_threat_level(self):
        engine = ThreatAssessmentEngine()
        assert engine.overall_threat_level() == ThreatLevel.LOW
        engine.assess(collision_count=1)
        assert engine.overall_threat_level() == ThreatLevel.CRITICAL

    def test_history(self):
        engine = ThreatAssessmentEngine()
        engine.assess(wind_speed=5.0)
        engine.assess(collision_count=1)
        assert engine.history_len() == 2

    def test_clear(self):
        engine = ThreatAssessmentEngine()
        engine.assess(collision_count=1)
        engine.clear()
        assert engine.history_len() == 0
