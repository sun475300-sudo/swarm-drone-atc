"""
FlightPathPlanner 단위 테스트
"""
from __future__ import annotations

import numpy as np
import pytest

from src.airspace_control.planning.flight_path_planner import FlightPathPlanner

pytestmark = pytest.mark.integration


@pytest.fixture
def planner_no_nfz(airspace_bounds):
    return FlightPathPlanner(
        airspace_bounds=airspace_bounds,
        no_fly_zones=[],
        grid_resolution_m=50.0,
        cruise_altitude_m=60.0,
    )


@pytest.fixture
def planner_with_nfz(airspace_bounds, no_fly_zones):
    return FlightPathPlanner(
        airspace_bounds=airspace_bounds,
        no_fly_zones=no_fly_zones,
        grid_resolution_m=50.0,
        cruise_altitude_m=60.0,
    )


class TestPlanRoute:
    def test_returns_route_with_waypoints(self, planner_no_nfz):
        origin = np.array([-500.0, -500.0, 0.0])
        dest   = np.array([ 500.0,  500.0, 0.0])
        route = planner_no_nfz.plan_route("D0", origin, dest)
        assert len(route.waypoints) >= 2

    def test_first_waypoint_near_origin(self, planner_no_nfz):
        origin = np.array([-500.0, -500.0, 0.0])
        dest   = np.array([ 500.0,  500.0, 0.0])
        route = planner_no_nfz.plan_route("D0", origin, dest)
        wp0 = route.waypoints[0].position
        assert np.linalg.norm(wp0[:2] - origin[:2]) < 100.0

    def test_last_waypoint_near_dest(self, planner_no_nfz):
        origin = np.array([-500.0, -500.0, 0.0])
        dest   = np.array([ 500.0,  500.0, 0.0])
        route = planner_no_nfz.plan_route("D0", origin, dest)
        wpN = route.waypoints[-1].position
        assert np.linalg.norm(wpN[:2] - dest[:2]) < 100.0

    def test_nfz_avoidance(self, planner_with_nfz):
        """NFZ 중심을 통과하는 직선 경로를 피해야 한다."""
        origin = np.array([-800.0, 0.0, 0.0])
        dest   = np.array([ 800.0, 0.0, 0.0])
        route = planner_with_nfz.plan_route("D0", origin, dest)
        # 모든 순항 웨이포인트가 NFZ 반경 바깥이어야 함
        nfz_center = np.array([0.0, 0.0])
        nfz_radius = 200.0
        for wp in route.waypoints[1:-1]:  # 이륙/착륙 제외
            dist = np.linalg.norm(wp.position[:2] - nfz_center)
            assert dist >= nfz_radius - 60.0, (
                f"Waypoint {wp.position[:2]} is inside NFZ (dist={dist:.1f})"
            )

    def test_same_origin_and_dest(self, planner_no_nfz):
        pos = np.array([100.0, 100.0, 0.0])
        route = planner_no_nfz.plan_route("D0", pos, pos.copy())
        assert len(route.waypoints) >= 1


class TestEstimateCost:
    def test_nonzero_distance(self, planner_no_nfz):
        origin = np.array([-500.0, 0.0, 0.0])
        dest   = np.array([ 500.0, 0.0, 0.0])
        route = planner_no_nfz.plan_route("D0", origin, dest)
        cost = planner_no_nfz.estimate_cost(route)
        assert cost.distance_m > 0.0
        assert cost.duration_s > 0.0
        assert cost.energy_wh >= 0.0
        assert 0.0 <= cost.risk_score <= 1.0

    def test_zero_distance_route(self, planner_no_nfz):
        pos = np.array([0.0, 0.0, 0.0])
        route = planner_no_nfz.plan_route("D0", pos, pos.copy())
        cost = planner_no_nfz.estimate_cost(route)
        assert cost.distance_m >= 0.0


class TestNoFlyZone:
    def test_route_leaves_a_zone_outward_and_never_enters_it(self, planner_with_nfz):
        """금지구역 안에서 출발해도 중심에서 멀어지며 빠져나오고, 다시 들어가지 않는다."""
        origin, dest = np.array([-100.0, 50.0, 0.0]), np.array([1500.0, -200.0, 0.0])
        assert planner_with_nfz.in_no_fly_zone(origin)
        route = planner_with_nfz.plan_route("D0", origin, dest)
        points = np.array([wp.position[:2] for wp in route.waypoints])
        path = np.concatenate([np.linspace(a, b, 50) for a, b in zip(points, points[1:])])
        distance = np.linalg.norm(path, axis=1)
        out = int(np.argmax(distance >= 200.0))
        assert (distance[out:] >= 200.0).all()
        assert (np.diff(distance[:out]) >= -5.0).all()

    def test_destination_beside_a_zone_is_reached_without_crossing_it(self, planner_with_nfz):
        """구역 여유 폭 안(반경 200m, 격자 50m)의 목적지도 구역을 가로지르지 않고 도착한다."""
        origin, dest = np.array([-1500.0, 0.0, 0.0]), np.array([225.0, 0.0, 0.0])
        route = planner_with_nfz.plan_route("D0", origin, dest)
        points = np.array([wp.position[:2] for wp in route.waypoints])
        path = np.concatenate([np.linspace(a, b, 50) for a, b in zip(points, points[1:])])
        assert np.linalg.norm(path, axis=1).min() >= 199.0
        assert np.allclose(points[-1], dest[:2])
