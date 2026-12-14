"""From-scratch DFS graph search."""

from ._common import reconstruct

def dfs(graph, start, goal, positions=None):
    # Iterative DFS follows adjacency order without Python recursion limits.
    # Mark on expansion so pending siblings do not preempt deeper DFS routes.
    frontier = [(start, None)]
    parents = {}
    expanded = []
    while frontier:
        node, parent = frontier.pop()
        if node in parents:
            continue
        parents[node] = parent
        if node == goal:
            return (*reconstruct(parents, goal), expanded)
        expanded.append(node)
        for neighbor, _, edge_id in reversed(graph[node]):
            if neighbor not in parents:
                frontier.append((neighbor, (node, edge_id)))
    return [], [], expanded

