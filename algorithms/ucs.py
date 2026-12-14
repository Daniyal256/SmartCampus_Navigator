"""Uniform-cost search: minimum total walking distance."""

from ._common import best_first


def ucs(graph, start, goal, positions=None):
    return best_first(graph, start, goal, lambda _: 0.0)
