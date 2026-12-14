"""Stable, serializable result shared by algorithms, agent, CLI and UI."""

from __future__ import annotations
from dataclasses import asdict, dataclass
from typing import Optional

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

