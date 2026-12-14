"""From-scratch BFS graph search."""

from collections import deque
from ._common import reconstruct

def bfs(graph, start, goal, positions=None):
    frontier = deque([start])
    parents = {start: None}
    expanded = []
    while frontier:
        node = frontier.popleft()
        if node == goal:
            return (*reconstruct(parents, goal), expanded)
        expanded.append(node)
        for neighbor, _, edge_id in graph[node]:
            if neighbor not in parents:
                parents[neighbor] = (node, edge_id)
                frontier.append(neighbor)
    return [], [], expanded

