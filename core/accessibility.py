"""Temporary edge filtering without mutating the campus graph."""

from .errors import DatasetError


def available_edges(edges, blocked_edges=(), avoid_stairs=False):
    blocked = set(blocked_edges)
    unknown = blocked - {edge["id"] for edge in edges}
    if unknown:
        raise DatasetError(f"Unknown blocked edges: {sorted(unknown)}")
    return [edge for edge in edges if edge["id"] not in blocked
            and not (avoid_stairs and edge["stairs"])]
