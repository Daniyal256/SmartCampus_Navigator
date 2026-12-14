"""Deterministic graph search using only Python's standard library.

Use ``search(campus, start, goal, algorithm=...)``. The campus loader validates
positive distances and metre coordinates before these algorithms run.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import asdict, dataclass
from heapq import heappop, heappush
from itertools import count
from time import perf_counter
from typing import Optional

from smart_navigator.data import Campus


ALGORITHMS = ("bfs", "dfs", "ucs", "astar", "bidirectional")


@dataclass(frozen=True)
class SearchResult:
    algorithm: str
    start: str
    goal: str
    found: bool
    path: tuple[str, ...]
    edge_ids: tuple[str, ...]
    distance_m: Optional[float]
    expanded_order: tuple[str, ...]
    elapsed_s: float

    @property
    def nodes_expanded(self):
        return len(self.expanded_order)

    @property
    def hops(self):
        return len(self.edge_ids) if self.found else None

    def to_dict(self):
        """JSON-ready result; unreachable costs are null, never infinity."""
        result = asdict(self)
        for key in ("path", "edge_ids", "expanded_order"):
            result[key] = list(result[key])
        result.update(nodes_expanded=self.nodes_expanded, hops=self.hops)
        return result


def _reconstruct(parents, goal):
    path, edges = [goal], []
    current = goal
    while parents[current] is not None:
        previous, edge_id = parents[current]
        path.append(previous)
        edges.append(edge_id)
        current = previous
    return list(reversed(path)), list(reversed(edges))


def _bfs(graph, start, goal, positions):
    frontier = deque([start])
    parents = {start: None}
    expanded = []
    while frontier:
        node = frontier.popleft()
        if node == goal:
            return (*_reconstruct(parents, goal), expanded)
        expanded.append(node)
        for neighbor, _, edge_id in graph[node]:
            if neighbor not in parents:
                parents[neighbor] = (node, edge_id)
                frontier.append(neighbor)
    return [], [], expanded


def _dfs(graph, start, goal, positions):
    # Iterative DFS follows adjacency order without Python recursion limits.
    # Mark on expansion so pending siblings do not preempt deeper DFS routes.
    frontier = [(start, None)]
    parents = {}
    expanded = []
    while frontier:
        node, parent = frontier.pop()
        if node in parents:
            continue
        parents[node] = parent
        if node == goal:
            return (*_reconstruct(parents, goal), expanded)
        expanded.append(node)
        for neighbor, _, edge_id in reversed(graph[node]):
            if neighbor not in parents:
                frontier.append((neighbor, (node, edge_id)))
    return [], [], expanded


def _best_first(graph, start, goal, heuristic):
    order = count()
    frontier = [(heuristic(start), next(order), 0.0, start)]
    costs = {start: 0.0}
    parents = {start: None}
    expanded = []
    while frontier:
        _, _, cost, node = heappop(frontier)
        if cost != costs[node]:
            continue  # Discard an entry superseded by a cheaper route.
        if node == goal:
            return (*_reconstruct(parents, goal), expanded)
        expanded.append(node)
        for neighbor, distance, edge_id in graph[node]:
            candidate = cost + distance
            if candidate < costs.get(neighbor, math.inf):
                costs[neighbor] = candidate
                parents[neighbor] = (node, edge_id)
                heappush(frontier, (candidate + heuristic(neighbor),
                                    next(order), candidate, neighbor))
    return [], [], expanded


def _ucs(graph, start, goal, positions):
    return _best_first(graph, start, goal, lambda _: 0.0)


def _astar(graph, start, goal, positions):
    return _best_first(graph, start, goal,
                       lambda node: math.dist(positions[node], positions[goal]))


def _bidirectional(graph, start, goal, positions):
    if start == goal:
        return [start], [], []
    forward, backward = [start], [goal]
    forward_parents, backward_parents = {start: None}, {goal: None}
    forward_depth, backward_depth = {start: 0}, {goal: 0}
    expanded = []

    while forward and backward:
        # Expand a complete BFS layer on the smaller side. Meeting candidates
        # are compared only after that layer, preserving the fewest-hop bound.
        from_start = len(forward) <= len(backward)
        layer = forward if from_start else backward
        parents = forward_parents if from_start else backward_parents
        depths = forward_depth if from_start else backward_depth
        other_depths = backward_depth if from_start else forward_depth
        next_layer = []
        meeting = None
        best_hops = math.inf
        for node in layer:
            expanded.append(node)
            for neighbor, _, edge_id in graph[node]:
                if neighbor not in parents:
                    parents[neighbor] = (node, edge_id)
                    depths[neighbor] = depths[node] + 1
                    next_layer.append(neighbor)
                if neighbor in other_depths:
                    hops = depths[neighbor] + other_depths[neighbor]
                    if hops < best_hops:
                        meeting, best_hops = neighbor, hops
        if meeting is not None:
            left_path, left_edges = _reconstruct(forward_parents, meeting)
            right_path, right_edges = _reconstruct(backward_parents, meeting)
            return (left_path + list(reversed(right_path))[1:],
                    left_edges + list(reversed(right_edges)), expanded)
        if from_start:
            forward = next_layer
        else:
            backward = next_layer
    return [], [], expanded


_IMPLEMENTATIONS = {
    "bfs": _bfs, "dfs": _dfs, "ucs": _ucs,
    "astar": _astar, "bidirectional": _bidirectional,
}


def search(campus: Campus, start: str, goal: str, *, algorithm="astar",
           blocked_edges=(), avoid_stairs=False) -> SearchResult:
    """Find a route on a validated campus without modifying its dataset.

    UCS/A* minimize distance; BFS/bidirectional BFS minimize hops; DFS returns
    a valid route. A* uses straight-line distance in metres. Stable dataset
    adjacency order and insertion-order heap ties make routes reproducible.

    Expansion means examining a node's neighbors, excluding a goal popped for
    immediate return. Bidirectional expansions count work in each direction,
    so the same node can appear twice. Runtime excludes graph preparation and
    result formatting; evaluation will measure memory separately.

    Unknown algorithms, endpoints or closures raise ValueError (DatasetError
    for closures). Known but unreachable destinations return found=False.
    """
    if algorithm not in _IMPLEMENTATIONS:
        raise ValueError(f"Unknown algorithm {algorithm!r}; choose from {ALGORITHMS}")
    nodes = campus.nodes
    for node in (start, goal):
        if node not in nodes:
            raise ValueError(f"Unknown location {node!r} in campus {campus.data['campus_id']}")
    graph = campus.adjacency(blocked_edges=blocked_edges, avoid_stairs=avoid_stairs)
    positions = {node_id: node["position_m"] for node_id, node in nodes.items()}
    edge_distances = {edge["id"]: edge["distance_m"] for edge in campus.data["edges"]}
    began = perf_counter()
    path, edges, expanded = _IMPLEMENTATIONS[algorithm](graph, start, goal, positions)
    elapsed = perf_counter() - began
    return SearchResult(
        algorithm=algorithm, start=start, goal=goal, found=bool(path),
        path=tuple(path), edge_ids=tuple(edges),
        distance_m=math.fsum(edge_distances[edge_id] for edge_id in edges) if path else None,
        expanded_order=tuple(expanded), elapsed_s=elapsed,
    )
