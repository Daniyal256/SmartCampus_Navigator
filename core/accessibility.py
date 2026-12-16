"""Request-local closures and explicit accessibility policies."""

from collections.abc import Mapping

from .errors import DatasetError


def normalize_blocked_edges(blocked_edges):
    """Snapshot and validate an iterable once, including one-shot generators."""
    if isinstance(blocked_edges, (str, bytes, Mapping)):
        raise DatasetError("blocked_edges must be an iterable of edge IDs, not a string or mapping")
    try:
        closures = tuple(blocked_edges)
    except TypeError as error:
        raise DatasetError("blocked_edges must be an iterable of edge IDs") from error
    if any(not isinstance(edge_id, str) or not edge_id.strip() for edge_id in closures):
        raise DatasetError("blocked_edges must contain nonempty string IDs")
    return frozenset(closures)


def available_edges(edges, blocked_edges=(), avoid_stairs=False, require_step_free=False):
    """Filter validated edges without storing closures or changing records.

    Avoid-stairs removes only stairs. Require-step-free additionally excludes
    unknown/not_step_free records, relying on the dataset's declared status.
    Neither policy verifies physical accessibility.
    """
    for name, flag in (("avoid_stairs", avoid_stairs), ("require_step_free", require_step_free)):
        if type(flag) is not bool:
            raise ValueError(f"{name} must be a boolean")
    blocked = normalize_blocked_edges(blocked_edges)
    edges = tuple(edges)
    unknown = blocked - {edge["id"] for edge in edges}
    if unknown:
        raise DatasetError(f"Unknown blocked edges: {sorted(unknown)}")
    return [edge for edge in edges if edge["id"] not in blocked
            and not ((avoid_stairs or require_step_free) and edge["stairs"])
            and not (require_step_free and edge["accessibility"] != "verified_step_free")]
