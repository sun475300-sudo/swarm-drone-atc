"""
전력 모델 단위 테스트
"""
from __future__ import annotations

import pytest

from simulation.drone_agent import _estimate_power_w
from src.airspace_control.agents.drone_profiles import DRONE_PROFILES

pytestmark = pytest.mark.unit


# ── _estimate_power_w 테스트 ──────────────────────────────────


class TestEstimatePowerW:
    """정밀 동력 모델 단위 테스트"""

    PROFILE = DRONE_PROFILES["COMMERCIAL_DELIVERY"]

    def test_hover_baseline(self):
        """속도 0, 기본 고도 → 호버 전력만"""
        p = _estimate_power_w(0.0, self.PROFILE)
        assert p > 0
        # 호버 전력 = battery_wh * 3600 / (endurance_min * 60)
        expected_hover = self.PROFILE.battery_wh * 3600.0 / (self.PROFILE.endurance_min * 60.0)
        # 고도 보정 포함이므 약간 높아야 함
        assert p >= expected_hover * 0.99

    def test_speed_increases_power(self):
        """속도 증가 → 전력 증가"""
        p0 = _estimate_power_w(0.0, self.PROFILE)
        p5 = _estimate_power_w(5.0, self.PROFILE)
        p15 = _estimate_power_w(15.0, self.PROFILE)
        assert p5 > p0
        assert p15 > p5

    def test_headwind_increases_power(self):
        """역풍 → 실효 속도 증가 → 전력 증가"""
        p_no_wind = _estimate_power_w(10.0, self.PROFILE, headwind_ms=0.0)
        p_headwind = _estimate_power_w(10.0, self.PROFILE, headwind_ms=10.0)
        assert p_headwind > p_no_wind

    def test_altitude_correction(self):
        """고도 증가 → 공기밀도 저하 → 전력 증가"""
        p_low = _estimate_power_w(10.0, self.PROFILE, altitude_m=30.0)
        p_high = _estimate_power_w(10.0, self.PROFILE, altitude_m=120.0)
        assert p_high > p_low

    def test_climb_adds_power(self):
        """상승 → 추가 전력"""
        p_level = _estimate_power_w(10.0, self.PROFILE, climb_rate_ms=0.0)
        p_climb = _estimate_power_w(10.0, self.PROFILE, climb_rate_ms=3.0)
        assert p_climb > p_level

    def test_descent_reduces_power(self):
        """하강 → 전력 약간 감소 (회수)"""
        p_level = _estimate_power_w(10.0, self.PROFILE, climb_rate_ms=0.0)
        p_desc = _estimate_power_w(10.0, self.PROFILE, climb_rate_ms=-2.0)
        assert p_desc < p_level

    def test_never_negative(self):
        """전력은 항상 0 이상"""
        p = _estimate_power_w(0.0, self.PROFILE, climb_rate_ms=-10.0)
        assert p >= 0.0

    def test_zero_endurance_safe(self):
        """endurance_min=0 프로파일 → ZeroDivision 없음"""
        from dataclasses import replace
        zero_profile = replace(self.PROFILE, endurance_min=0.0)
        p = _estimate_power_w(10.0, zero_profile)
        assert p > 0  # endurance_s가 max(0, 1.0)으로 클램핑됨

    def test_all_profiles(self):
        """모든 드론 프로파일에서 크래시 없이 계산"""
        for name, profile in DRONE_PROFILES.items():
            p = _estimate_power_w(profile.cruise_speed_ms, profile)
            assert p > 0, f"{name} profile failed"


