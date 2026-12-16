"""Weighted undirected walking graph, independent of UI and rendering."""

from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from .accessibility import available_edges

@dataclass(frozen=True)
class Campus:
    data: dict[str, Any]

    @property
    def nodes(self) -> dict[str, dict[str, Any]]:
        return {node["id"]: node for node in self.data["nodes"]}

    def adjacency(self, blocked_edges=(), avoid_stairs=False, require_step_free=False):
        """Return an undirected graph; preserve the original dataset.

        Entries are (neighbor_id, distance_m, edge_id). Avoiding stairs does
        not certify wheelchair accessibility. require_step_free additionally
        excludes unknown/not_step_free declarations, using the same policy as
        the agent. Each call returns a fresh graph.
        """
        graph = {node_id: [] for node_id in self.nodes}
        for edge in available_edges(self.data["edges"], blocked_edges, avoid_stairs, require_step_free):
            a, b, distance = edge["from"], edge["to"], edge["distance_m"]
            graph[a].append((b, distance, edge["id"]))
            graph[b].append((a, distance, edge["id"]))
        return graph

    def connected_components(self):
        graph = self.adjacency()
        remaining = set(graph)
        components = []
        while remaining:
            seen = set()
            pending = [min(remaining)]
            while pending:
                current = pending.pop()
                if current in seen:
                    continue
                seen.add(current)
                pending.extend(neighbor for neighbor, _, _ in graph[current])
            remaining -= seen
            components.append(sorted(seen))
        return components

    def readiness_issues(self):
        """Assignment readiness is separate from structural validity."""
        issues = []
        if len(self.data["nodes"]) < 25:
            issues.append("Needs at least 25 locations")
        if len(self.data["edges"]) < 40:
            issues.append("Needs at least 40 unique undirected connections")
        if len(self.data["queries"]) < 10:
            issues.append("Needs at least 10 benchmark queries")
        if len(self.connected_components()) != 1:
            issues.append("Walking graph must be nonempty and connected")
        if self.data["status"] != "collected":
            issues.append("Dataset is a template or synthetic example")
        return issues


# Descriptive alias for integrations; Campus remains backward compatible.
WeightedGraph = Campus
