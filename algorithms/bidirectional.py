"""Weighted bidirectional Dijkstra for undirected, nonnegative-cost graphs."""

import math
from heapq import heappop, heappush
from itertools import count

from ._common import reconstruct


def bidirectional(graph, start, goal, positions=None):
    """Stop when the two frontier lower bounds cannot beat the best full route.

    A first meeting is only a candidate: stopping there can return a more
    expensive route. Stale/settled entries are removed before reading minima.
    The campus loader enforces strictly positive undirected edge costs.
    """
    if start == goal:
        return [start], [], []
    order = count()
    heaps = [[(0.0, next(order), start)], [(0.0, next(order), goal)]]
    distances = [{start: 0.0}, {goal: 0.0}]
    parents = [{start: None}, {goal: None}]
    settled = [set(), set()]
    best_cost, meeting = math.inf, None
    expanded = []

    while True:
        for side in (0, 1):
            heap = heaps[side]
            while heap and (heap[0][2] in settled[side]
                            or heap[0][0] != distances[side][heap[0][2]]):
                heappop(heap)
        if not heaps[0] or not heaps[1]:
            break
        if heaps[0][0][0] + heaps[1][0][0] >= best_cost:
            break
        side = 0 if heaps[0][0][0] <= heaps[1][0][0] else 1
        other = 1 - side
        cost, _, node = heappop(heaps[side])
        settled[side].add(node)
        expanded.append(node)
        if node in distances[other] and cost + distances[other][node] < best_cost:
            best_cost, meeting = cost + distances[other][node], node
        for neighbor, weight, edge_id in graph[node]:
            candidate = cost + weight
            if neighbor not in settled[side] and candidate < distances[side].get(neighbor, math.inf):
                distances[side][neighbor] = candidate
                parents[side][neighbor] = (node, edge_id)
                heappush(heaps[side], (candidate, next(order), neighbor))
            if neighbor in distances[other] and neighbor in distances[side]:
                combined = distances[side][neighbor] + distances[other][neighbor]
                if combined < best_cost:
                    best_cost, meeting = combined, neighbor

    if meeting is None:
        return [], [], expanded
    left, left_edges = reconstruct(parents[0], meeting)
    right, right_edges = reconstruct(parents[1], meeting)
    return left + list(reversed(right))[1:], left_edges + list(reversed(right_edges)), expanded
