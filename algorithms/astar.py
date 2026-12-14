"""A* search with a validated straight-line heuristic."""

from ._common import best_first
from core.heuristics import euclidean


def astar(graph, start, goal, positions):
    return best_first(graph, start, goal, euclidean(positions, goal))
