"""
CBS (Conflict-Based Search) 다중 에이전트 경로 계획
분산 드론 시스템에서 전역 충돌 없는 경로 세트를 계산

알고리즘:
  High Level: 충돌 트리(CT) 탐색 - 제약 조건 추가하며 최적 경로 쌍 탐색
  Low Level:  개별 드론 A* 경로 계획 (제약 조건 적용)

참고: Sharon et al. (2015) "Conflict-based search for optimal multi-agent pathfinding"
"""

from __future__ import annotations

import heapq
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import count

import numpy as np

# 공역 그리드 설정
GRID_RESOLUTION = 50.0  # 격자 해상도 (m) - 드론 이격 기준에 맞춤
TIME_STEP = 1.0  # 시간 스텝 (s)


@dataclass
class GridNode:
    """공역 격자 노드"""

    x: int
    y: int
    z: int

    def __eq__(self, other):
        return (self.x, self.y, self.z) == (other.x, other.y, other.z)

    def __hash__(self):
        return hash((self.x, self.y, self.z))

    def to_position(self, res: float = GRID_RESOLUTION) -> np.ndarray:
        """``to_position`` 동작을 수행한다."""
        return np.array([self.x * res, self.y * res, self.z * res])


@dataclass(order=True)
class AStarNode:
    """A* 탐색 노드. f가 같으면 목표에 가까운 쪽, 그다음은 출발-목표 직선에 가까운 쪽부터 펼친다."""

    f: float
    h: float
    drift: float
    g: float = field(compare=False)
    node: GridNode = field(compare=False)
    t: int = field(compare=False)  # 시간 스텝
    parent: AStarNode | None = field(compare=False, default=None)


@dataclass
class Constraint:
    """CBS 제약 조건"""

    drone_id: str
    node: GridNode
    t: int  # 금지 시간 스텝


@dataclass
class Conflict:
    """두 드론 간 충돌"""

    drone_a: str
    drone_b: str
    node: GridNode
    t: int


@dataclass
class CTNode:
    """충돌 트리 노드"""

    constraints: list[Constraint]
    paths: dict[str, list[GridNode]]
    cost: float  # 모든 경로 합산 비용


def heuristic(node: GridNode, goal: GridNode) -> float:
    """맨해튼 거리 휴리스틱 (3D)"""
    return abs(node.x - goal.x) + abs(node.y - goal.y) + abs(node.z - goal.z)


# 6방향 이동 + 정지(wait). 호출마다 재생성하지 않도록 모듈 상수로 1회만 생성(순서 보존).
_CBS_MOVES_3D = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1), (0, 0, 0))


def get_neighbors(node: GridNode, bounds: dict) -> list[GridNode]:
    """6방향 이웃 + 정지(wait) 포함"""
    neighbors = []
    for dx, dy, dz in _CBS_MOVES_3D:
        nx, ny, nz = node.x + dx, node.y + dy, node.z + dz
        if (
            bounds["x"][0] <= nx <= bounds["x"][1]
            and bounds["y"][0] <= ny <= bounds["y"][1]
            and bounds["z"][0] <= nz <= bounds["z"][1]
        ):
            neighbors.append(GridNode(nx, ny, nz))
    return neighbors


def low_level_astar(
    start: GridNode,
    goal: GridNode,
    constraints: list[Constraint],
    drone_id: str,
    bounds: dict,
    max_time: int = 200,
    max_iterations: int = 10000,
    passable: Callable[[GridNode, GridNode], bool] | None = None,
) -> list[GridNode]:
    """
    제약 조건을 고려한 시공간 A* (Low Level CBS)

    passable(현재 칸, 다음 칸)이 False면 그 이동을 쓰지 않는다 (비행금지구역).
    """
    constraint_set = {(c.node, c.t) for c in constraints if c.drone_id == drone_id}
    line_x, line_y = start.x - goal.x, start.y - goal.y

    open_heap: list[AStarNode] = []
    h_start = heuristic(start, goal)
    start_node = AStarNode(f=h_start, h=h_start, drift=0, g=0, node=start, t=0)
    heapq.heappush(open_heap, start_node)

    visited = {}
    iterations = 0

    while open_heap:
        iterations += 1
        if iterations > max_iterations:
            return []  # 타임아웃

        current = heapq.heappop(open_heap)

        if current.node == goal:
            # 경로 역추적
            path = []
            node = current
            while node is not None:
                path.append(node.node)
                node = node.parent
            return list(reversed(path))

        state = (current.node, current.t)
        if state in visited:
            continue
        visited[state] = current.g

        if current.t >= max_time:
            continue

        for neighbor in get_neighbors(current.node, bounds):
            next_t = current.t + 1
            if (neighbor, next_t) in constraint_set:
                continue  # 제약 조건 위반
            if passable is not None and not passable(current.node, neighbor):
                continue

            g_new = current.g + 1
            h_new = heuristic(neighbor, goal)
            drift = abs((neighbor.x - goal.x) * line_y - (neighbor.y - goal.y) * line_x)
            next_node = AStarNode(
                f=g_new + h_new, h=h_new, drift=drift, g=g_new, node=neighbor, t=next_t, parent=current
            )
            heapq.heappush(open_heap, next_node)

    return []  # 경로 없음


def detect_conflict(paths: dict[str, list[GridNode]], stay_at_goal: bool = True) -> Conflict | None:
    """모든 드론 쌍에서 첫 번째 충돌 탐지. stay_at_goal=False면 도착한 드론은 착륙해 격자에서 빠진다."""
    drone_ids = list(paths.keys())
    if not paths:
        return None
    max_t = max(len(p) for p in paths.values())

    for i in range(len(drone_ids)):
        for j in range(i + 1, len(drone_ids)):
            id_a, id_b = drone_ids[i], drone_ids[j]
            path_a, path_b = paths[id_a], paths[id_b]

            for t in range(max_t if stay_at_goal else min(len(path_a), len(path_b))):
                node_a = path_a[min(t, len(path_a) - 1)]
                node_b = path_b[min(t, len(path_b) - 1)]

                if node_a == node_b:
                    return Conflict(id_a, id_b, node_a, t)

                # 에지 충돌 (스왑)
                if t > 0:
                    prev_a = path_a[min(t - 1, len(path_a) - 1)]
                    prev_b = path_b[min(t - 1, len(path_b) - 1)]
                    if node_a == prev_b and node_b == prev_a:
                        return Conflict(id_a, id_b, node_a, t)

    return None


def cbs_plan(
    starts: dict[str, GridNode],
    goals: dict[str, GridNode],
    bounds: dict,
    max_ct_nodes: int = 1000,
    max_astars: int = 50,
    max_time: int = 200,
    max_iterations: int = 10000,
    passable: Callable[[GridNode, GridNode], bool] | None = None,
    stay_at_goal: bool = True,
    time_limit_s: float | None = None,
) -> dict[str, list[GridNode]]:
    """
    CBS 메인 알고리즘
    충돌 없는 경로 세트 반환

    Args:
        starts:  {drone_id: start_node}
        goals:   {drone_id: goal_node}
        bounds:  {"x": [min, max], "y": [...], "z": [...]}
        max_ct_nodes: CBS 트리 최대 노드 수
        max_astars: A* 호출 최대 횟수 (시간 제한)
        max_time, max_iterations, passable: low_level_astar 참고
        stay_at_goal: detect_conflict 참고
        time_limit_s: 실제 계산 시간 제한 (초). None이면 제한 없음

    Returns:
        {drone_id: [GridNode, ...]} 충돌 없는 경로. 예산을 넘기면 그때까지의 미완성 경로를
        돌려주므로, 호출자는 목표 도달과 detect_conflict를 확인한 뒤 써야 한다.
    """
    deadline = time.perf_counter() + (math.inf if time_limit_s is None else time_limit_s)
    drone_ids = list(starts.keys())
    limits = {"max_time": max_time, "max_iterations": max_iterations, "passable": passable}

    # 초기 경로 계산 (제약 조건 없음)
    initial_paths = {}
    astar_calls = 0
    for did in drone_ids:
        path = low_level_astar(starts[did], goals[did], [], did, bounds, **limits)
        astar_calls += 1
        if astar_calls > max_astars:
            break
        if not path:
            # 경로 없음 → 시작 위치에서 대기
            initial_paths[did] = [starts[did]]
        else:
            initial_paths[did] = path

    if astar_calls > max_astars:
        return initial_paths  # 시간 초과 시 현재 경로 반환

    root = CTNode(constraints=[], paths=initial_paths, cost=sum(len(p) for p in initial_paths.values()))

    # Equal-cost nodes must be expanded in a reproducible order across processes.
    sequence = count()
    open_list = [(root.cost, next(sequence), root)]
    current_ct = root
    explored = 0

    while open_list and explored < max_ct_nodes:
        if astar_calls > max_astars or time.perf_counter() > deadline:
            break
        _, _, current_ct = heapq.heappop(open_list)
        explored += 1

        conflict = detect_conflict(current_ct.paths, stay_at_goal)
        if conflict is None:
            return current_ct.paths  # 충돌 없음 → 완료

        # 두 드론에 각각 제약 조건 추가 → 두 자식 노드 생성
        for constrained_id in [conflict.drone_a, conflict.drone_b]:
            new_constraint = Constraint(constrained_id, conflict.node, conflict.t)
            new_constraints = current_ct.constraints + [new_constraint]

            new_paths = dict(current_ct.paths)
            new_path = low_level_astar(
                starts[constrained_id], goals[constrained_id], new_constraints, constrained_id, bounds, **limits
            )
            astar_calls += 1
            if new_path:
                new_paths[constrained_id] = new_path

                child = CTNode(
                    constraints=new_constraints, paths=new_paths, cost=sum(len(p) for p in new_paths.values())
                )
                heapq.heappush(open_list, (child.cost, next(sequence), child))

    # 최대 탐색 노드 초과 → 현재 최선의 경로 반환
    return current_ct.paths


def position_to_grid(pos: np.ndarray, res: float = GRID_RESOLUTION) -> GridNode:
    """연속 위치 → 격자 노드"""
    return GridNode(
        x=int(round(pos[0] / res)),
        y=int(round(pos[1] / res)),
        z=int(round(pos[2] / res)),
    )
