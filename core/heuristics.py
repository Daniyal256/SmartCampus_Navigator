"""Admissible straight-line estimate for validated local metric graphs."""

import math


def euclidean(positions, goal):
    """Support planar or 3D metric positions; validation enforces edge bounds."""
    return lambda node: math.dist(positions[node], positions[goal])
