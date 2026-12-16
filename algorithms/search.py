"""Backward-compatible facade for the Member 1 navigation agent.

Keep this import stable for the UI, CLI and Member 3 evaluation code. Algorithm
implementations live in their own modules and have no UI dependencies.
"""

from core.result import SearchResult

ALGORITHMS = ("bfs", "dfs", "ucs", "astar", "bidirectional")


def search(campus, start, goal, *, algorithm="astar", blocked_edges=(), avoid_stairs=False,
           require_step_free=False):
    """UCS, A* and bidirectional Dijkstra minimize distance; BFS minimizes hops.

    Runtime excludes loading/filtering and result formatting. An expansion is
    neighbor examination; bidirectional work is counted separately per side.
    """
    from core.agent import NavigationAgent

    return NavigationAgent(campus).plan(start, goal, algorithm=algorithm,
                                       blocked_edges=blocked_edges, avoid_stairs=avoid_stairs,
                                       require_step_free=require_step_free)


__all__ = ["ALGORITHMS", "SearchResult", "search"]
