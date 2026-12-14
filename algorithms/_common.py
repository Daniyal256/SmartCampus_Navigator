"""Parent-chain reconstruction and priority-queue relaxation helpers."""

import math
from heapq import heappop, heappush
from itertools import count

def reconstruct(parents, goal):
    path, edges = [goal], []
    current = goal
    while parents[current] is not None:
        previous, edge_id = parents[current]
        path.append(previous)
        edges.append(edge_id)
        current = previous
    return list(reversed(path)), list(reversed(edges))


def best_first(graph, start, goal, heuristic):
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
            return (*reconstruct(parents, goal), expanded)
        expanded.append(node)
        for neighbor, distance, edge_id in graph[node]:
            candidate = cost + distance
            if candidate < costs.get(neighbor, math.inf):
                costs[neighbor] = candidate
                parents[neighbor] = (node, edge_id)
                heappush(frontier, (candidate + heuristic(neighbor),
                                    next(order), candidate, neighbor))
    return [], [], expanded

