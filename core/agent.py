"""Goal-based agent: prepare the graph, search, and return the shared result."""

import math
from time import perf_counter

from .coordinates import node_position
from .result import SearchResult
from algorithms.bfs import bfs
from algorithms.dfs import dfs
from algorithms.ucs import ucs
from algorithms.astar import astar
from algorithms.bidirectional import bidirectional


IMPLEMENTATIONS = {"bfs": bfs, "dfs": dfs, "ucs": ucs,
                   "astar": astar, "bidirectional": bidirectional}


class NavigationAgent:
    """Reuse a validated Campus across queries; closures apply per request."""

    def __init__(self, campus):
        self.campus = campus

    def plan(self, start, goal, *, algorithm="astar", blocked_edges=(), avoid_stairs=False,
             require_step_free=False):
        """Plan from the unchanged graph using only this request's filters.

        Require-step-free uses declared verified_step_free non-stair edges;
        it is stricter than stair avoidance and does not certify the dataset.
        """
        if not isinstance(algorithm, str) or algorithm not in IMPLEMENTATIONS:
            raise ValueError(f"Unknown algorithm {algorithm!r}; choose from {tuple(IMPLEMENTATIONS)}")
        nodes = self.campus.nodes
        for node in (start, goal):
            if not isinstance(node, str) or node not in nodes:
                raise ValueError(f"Unknown location {node!r} in campus {self.campus.data['campus_id']}")
        graph = self.campus.adjacency(blocked_edges=blocked_edges, avoid_stairs=avoid_stairs,
                                      require_step_free=require_step_free)
        positions = {key: node_position(node) for key, node in nodes.items()}
        edge_distances = {edge["id"]: edge["distance_m"] for edge in self.campus.data["edges"]}
        began = perf_counter()
        path, edges, expanded = IMPLEMENTATIONS[algorithm](graph, start, goal, positions)
        elapsed = perf_counter() - began
        return SearchResult(
            algorithm=algorithm, start=start, goal=goal, found=bool(path),
            path=tuple(path), edge_ids=tuple(edges),
            distance_m=math.fsum(edge_distances[key] for key in edges) if path else None,
            expanded_order=tuple(expanded), elapsed_s=elapsed,
        )
