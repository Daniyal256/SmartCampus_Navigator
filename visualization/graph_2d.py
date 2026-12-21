"""Mandatory 2D visualization: NetworkX/Matplotlib campus graph with a highlighted route.

Python use (e.g. from Streamlit: ``st.pyplot(fig)``):

    from core.agent import NavigationAgent
    from core.data_loader import load_campus
    from visualization.graph_2d import draw_route

    campus = load_campus("data/examples/synthetic_benchmark")
    result = NavigationAgent(campus).plan("gate", "b_lab_2", algorithm="astar")
    fig = draw_route(campus, result)

Command line:

    python -m visualization.graph_2d --start gate --goal b_lab_2 --algorithm astar \
        --block lawn_ne__b_entrance --out results/graphs/route.png
    python -m visualization.graph_2d --start gate --goal b_lab_2 --algorithm all

Drawing conventions
- Node positions are the campus x/y metres. Upper floors share x/y with the
  ground floor, so they are drawn offset by ``FLOOR_OFFSET_M`` per floor
  (display only; search uses the real 3D coordinates).
- Grey solid = walkway, grey dashed = stairs, red dotted with x = closed edge,
  thick coloured line = route (colour = algorithm, same as the charts).
- Edge labels show distance in metres; route endpoints are marked S and G.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402

from algorithms import ALGORITHMS  # noqa: E402

COLORS = {"bfs": "#257de0", "dfs": "#f47230", "ucs": "#00b894",
          "astar": "#f2a600", "bidirectional": "#ee7fac"}
LABELS = {"bfs": "BFS", "dfs": "DFS", "ucs": "UCS", "astar": "A*", "bidirectional": "Bidirectional"}
TEXT, MUTED, EDGE, NODE, BLOCKED, SURFACE = "#191919", "#666666", "#b9b9b9", "#4a4a4a", "#d0312d", "#ffffff"
FLOOR_OFFSET_M = (22.0, 30.0)


def campus_graph(campus):
    """NetworkX graph built from the campus records (used for drawing only)."""
    graph = nx.Graph()
    for node_id, node in campus.nodes.items():
        graph.add_node(node_id, name=node["name"], floor=node.get("floor", 0),
                       pos=tuple(node["position_m"][:2]))
    for edge in campus.data["edges"]:
        graph.add_edge(edge["from"], edge["to"], id=edge["id"], weight=edge["distance_m"],
                       stairs=edge["stairs"])
    return graph


def display_positions(graph):
    pos = {}
    for node_id, data in graph.nodes(data=True):
        x, y = data["pos"]
        floor = data.get("floor") or 0
        pos[node_id] = (x + FLOOR_OFFSET_M[0] * floor, y + FLOOR_OFFSET_M[1] * floor)
    return pos


def _route_edges(result):
    return list(zip(result.path, result.path[1:])) if result and result.found else []


def draw_route(campus, results=None, *, blocked_edges=(), ax=None, show_edge_labels=True,
               show_node_labels=True, title=None):
    """Draw the campus graph and highlight one or more SearchResult routes.

    ``results`` may be a single SearchResult, a list of them, or None (graph only).
    Returns the Matplotlib Figure.
    """
    if results is None:
        results = []
    elif not isinstance(results, (list, tuple)):
        results = [results]
    graph = campus_graph(campus)
    pos = display_positions(graph)
    blocked = set(blocked_edges)
    if ax is None:
        fig, ax = plt.subplots(figsize=(12, 9), dpi=150)
    else:
        fig = ax.figure
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)

    walk = [(u, v) for u, v, d in graph.edges(data=True) if not d["stairs"] and d["id"] not in blocked]
    stairs = [(u, v) for u, v, d in graph.edges(data=True) if d["stairs"] and d["id"] not in blocked]
    closed = [(u, v) for u, v, d in graph.edges(data=True) if d["id"] in blocked]
    nx.draw_networkx_edges(graph, pos, edgelist=walk, edge_color=EDGE, width=1.4, ax=ax)
    nx.draw_networkx_edges(graph, pos, edgelist=stairs, edge_color=EDGE, width=1.4, style="dashed", ax=ax)
    if closed:
        nx.draw_networkx_edges(graph, pos, edgelist=closed, edge_color=BLOCKED, width=1.8,
                               style="dotted", ax=ax)
        for u, v in closed:
            (x1, y1), (x2, y2) = pos[u], pos[v]
            ax.plot((x1 + x2) / 2, (y1 + y2) / 2, marker="x", color=BLOCKED, markersize=9,
                    markeredgewidth=2.2, zorder=5)

    # Routes: widest first so overlapping routes stay visible.
    for rank, result in enumerate(results):
        edges = _route_edges(result)
        if not edges:
            continue
        nx.draw_networkx_edges(graph, pos, edgelist=edges, edge_color=COLORS.get(result.algorithm, TEXT),
                               width=7 - 1.3 * rank if len(results) > 1 else 5, alpha=0.9, ax=ax)

    nx.draw_networkx_nodes(graph, pos, node_size=60, node_color=NODE, edgecolors=SURFACE,
                           linewidths=1.5, ax=ax)
    endpoints = {}
    for result in results:
        endpoints.setdefault(result.start, "S")
        endpoints.setdefault(result.goal, "G")
    for node_id, letter in endpoints.items():
        x, y = pos[node_id]
        ax.scatter([x], [y], s=380, color=TEXT, zorder=6, edgecolors=SURFACE, linewidths=2)
        ax.text(x, y, letter, color=SURFACE, ha="center", va="center", fontsize=9,
                fontweight="bold", zorder=7)

    if show_node_labels:
        # Alternate labels above/below along rows of nodes with the same y to avoid collisions.
        rows = {}
        for node_id, (x, y) in pos.items():
            rows.setdefault(round(y / 5), []).append((x, node_id))
        below = {node_id for row in rows.values()
                 for i, (_, node_id) in enumerate(sorted(row)) if i % 2 == 1}
        for node_id, (x, y) in pos.items():
            floor = graph.nodes[node_id].get("floor") or 0
            label = graph.nodes[node_id]["name"] + (f" (F{floor})" if floor else "")
            offset = (4, -12) if node_id in below else (4, 5)
            ax.annotate(label, (x, y), xytext=offset, textcoords="offset points",
                        fontsize=6.5, color=TEXT, zorder=8,
                        bbox={"boxstyle": "round,pad=0.1", "fc": SURFACE, "ec": "none", "alpha": 0.7})
    if show_edge_labels:
        labels = {(u, v): f"{d['weight']:.0f}" for u, v, d in graph.edges(data=True)}
        nx.draw_networkx_edge_labels(graph, pos, edge_labels=labels, font_size=5.5,
                                     font_color=MUTED, rotate=False, ax=ax,
                                     bbox={"boxstyle": "round,pad=0.1", "fc": SURFACE, "ec": "none", "alpha": 0.8})

    # Legend: algorithm routes + edge conventions.
    handles = []
    for result in results:
        label = LABELS.get(result.algorithm, result.algorithm)
        info = (f"{label}: {result.distance_m:.1f} m, {result.hops} hops, "
                f"{result.nodes_expanded} expanded") if result.found else f"{label}: no route"
        handles.append(plt.Line2D([], [], color=COLORS.get(result.algorithm, TEXT), linewidth=4, label=info))
    handles.append(plt.Line2D([], [], color=EDGE, linewidth=1.4, label="Walkway"))
    handles.append(plt.Line2D([], [], color=EDGE, linewidth=1.4, linestyle="dashed", label="Stairs"))
    if closed:
        handles.append(plt.Line2D([], [], color=BLOCKED, linewidth=1.8, linestyle="dotted",
                                  marker="x", label="Closed path"))
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.04, 1.0), frameon=False,
              fontsize=8, labelcolor=TEXT)

    if title is None and results:
        first = results[0]
        title = f"{campus.nodes[first.start]['name']} → {campus.nodes[first.goal]['name']}"
    status = campus.data.get("status")
    subtitle = campus.data["name"] + {"collected": "", "template": "  ·  draft paths, survey pending",
                                      "synthetic": "  ·  invented layout"}.get(status, f"  ·  {status}")
    ax.set_title((title or campus.data["name"]) + "\n", color=TEXT, fontsize=12, loc="left")
    multi_floor = any(node.get("floor") for node in campus.nodes.values())
    ax.text(0, 1.01, subtitle + ("  ·  upper floors drawn offset" if multi_floor else ""), transform=ax.transAxes,
            fontsize=8, color=MUTED)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.tight_layout()
    return fig


def main(argv=None):
    from core.agent import NavigationAgent
    from core.data_loader import load_campus

    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Draw a highlighted route on the 2D campus graph.")
    parser.add_argument("--dataset", default=str(root / "data/campuses/e9"))
    parser.add_argument("--start", required=True)
    parser.add_argument("--goal", required=True)
    parser.add_argument("--algorithm", default="astar", choices=list(ALGORITHMS) + ["all"])
    parser.add_argument("--block", action="append", default=[], metavar="EDGE_ID")
    parser.add_argument("--avoid-stairs", action="store_true")
    parser.add_argument("--require-step-free", action="store_true")
    parser.add_argument("--out", default=str(root / "results/graphs/route.png"))
    args = parser.parse_args(argv)

    campus = load_campus(args.dataset)
    agent = NavigationAgent(campus)
    algorithms = ALGORITHMS if args.algorithm == "all" else (args.algorithm,)
    results = [agent.plan(args.start, args.goal, algorithm=a, blocked_edges=args.block,
                          avoid_stairs=args.avoid_stairs, require_step_free=args.require_step_free)
               for a in algorithms]
    fig = draw_route(campus, results, blocked_edges=args.block)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=SURFACE, bbox_inches="tight")
    for result in results:
        print(f"{result.algorithm:<13} found={result.found} distance={result.distance_m} "
              f"path={' > '.join(result.path)}")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
