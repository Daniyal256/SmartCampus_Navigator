"""Comparison charts for the four required metrics (static PNG, Matplotlib).

Charts produced by ``make_all(rows, out_dir)``:
    path_cost.png        per-query route cost (m), one bar per algorithm
    expanded_nodes.png   per-query expansion events
    execution_time.png   per-query median search time (microseconds)
    memory.png           per-query tracemalloc peak (KiB)
    overview.png         2x2 per-algorithm means of all four metrics

Colours follow a fixed per-algorithm order (never re-assigned by rank), so
the same algorithm has the same colour in every chart and in the 2D graph.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from algorithms import ALGORITHMS  # noqa: E402

COLORS = {"bfs": "#257de0", "dfs": "#f47230", "ucs": "#00b894",
          "astar": "#f2a600", "bidirectional": "#ee7fac"}
LABELS = {"bfs": "BFS", "dfs": "DFS", "ucs": "UCS", "astar": "A*", "bidirectional": "Bidirectional"}
TEXT, MUTED, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"

METRICS = [
    # key, file, title, axis label, scale
    ("path_cost_m", "path_cost", "Route cost per query", "Path cost (m)", 1.0),
    ("nodes_expanded", "expanded_nodes", "Nodes expanded per query", "Expansion events", 1.0),
    ("time_median_ms", "execution_time", "Median search time per query", "Time (µs)", 1000.0),
    ("memory_peak_kib", "memory", "Peak Python allocation per query", "tracemalloc peak (KiB)", 1.0),
]


def _style(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _algorithms(rows):
    present = {r["algorithm"] for r in rows}
    return [a for a in ALGORITHMS if a in present]


def per_query_chart(rows, key, title, ylabel, scale, path, title_suffix=""):
    algorithms = _algorithms(rows)
    queries = list(dict.fromkeys(r["query_id"] for r in rows))
    lookup = {(r["query_id"], r["algorithm"]): r for r in rows}
    n = len(algorithms)
    width = 0.8 / n
    fig, ax = plt.subplots(figsize=(max(9, 0.75 * len(queries) + 2), 4.6), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    _style(ax)
    for i, algorithm in enumerate(algorithms):
        xs, heights = [], []
        for q_index, query in enumerate(queries):
            value = lookup[(query, algorithm)][key]
            if value is None:
                continue
            xs.append(q_index - 0.4 + width * (i + 0.5))
            heights.append(value * scale)
        ax.bar(xs, heights, width=width, color=COLORS[algorithm], edgecolor=SURFACE,
               linewidth=1.0, label=LABELS[algorithm])
    # Mark queries with no route instead of drawing a misleading zero.
    for q_index, query in enumerate(queries):
        if all(lookup[(query, a)]["path_cost_m"] is None for a in algorithms) and key == "path_cost_m":
            ax.text(q_index, 0, "no route", ha="center", va="bottom", fontsize=8, color=MUTED, rotation=90)
        elif key == "path_cost_m" and all(lookup[(query, a)]["hops"] == 0 for a in algorithms):
            ax.text(q_index, 0, "start = goal", ha="center", va="bottom", fontsize=8, color=MUTED, rotation=90)
    ax.set_xticks(range(len(queries)))
    ax.set_xticklabels(queries)
    ax.set_xlim(-0.6, len(queries) - 0.4)
    ax.set_ylabel(ylabel, color=TEXT, fontsize=10)
    ax.set_xlabel("Benchmark query", color=TEXT, fontsize=10)
    ax.set_title(title + title_suffix, color=TEXT, fontsize=12, loc="left", pad=28)
    ax.legend(ncol=n, frameon=False, fontsize=9, loc="lower left", bbox_to_anchor=(0, 1.0),
              handlelength=1.0, labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def overview_chart(rows, path, title_suffix=""):
    algorithms = _algorithms(rows)
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    for ax, (key, _, title, label, scale) in zip(axes.flat, METRICS):
        _style(ax)
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, color=GRID, linewidth=0.8)
        means = []
        for algorithm in algorithms:
            values = [r[key] for r in rows if r["algorithm"] == algorithm and r[key] is not None
                      and not (key == "path_cost_m" and not r["hops"])]
            means.append(sum(values) / len(values) * scale if values else 0.0)
        ys = list(range(len(algorithms)))[::-1]
        ax.barh(ys, means, height=0.6, color=[COLORS[a] for a in algorithms],
                edgecolor=SURFACE, linewidth=1.0)
        ax.set_yticks(ys)
        ax.set_yticklabels([LABELS[a] for a in algorithms], color=TEXT)
        top = max(means) if means else 1
        for y, value in zip(ys, means):
            ax.text(value + top * 0.02, y, f"{value:.1f}" if value >= 10 else f"{value:.2f}",
                    va="center", fontsize=8.5, color=TEXT)
        ax.set_xlim(0, top * 1.18 if top else 1)
        ax.set_title(f"Mean {label[0].lower() + label[1:]}", color=TEXT, fontsize=10, loc="left")
    fig.suptitle("Algorithm comparison - means over all queries" + title_suffix,
                 color=TEXT, fontsize=12, x=0.02, ha="left")
    fig.text(0.02, 0.005, "Path cost excludes unreachable and start = goal queries.",
             color=MUTED, fontsize=8)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def make_all(rows, out_dir, title_suffix=""):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for key, name, title, label, scale in METRICS:
        path = out_dir / f"{name}.png"
        per_query_chart(rows, key, title, label, scale, path, title_suffix)
        paths.append(path)
    overview = out_dir / "overview.png"
    overview_chart(rows, overview, title_suffix)
    paths.append(overview)
    return paths


def main(argv=None):
    """Regenerate charts from an existing benchmark_results.csv."""
    import argparse
    import csv

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--results", default="results/benchmark_results.csv")
    parser.add_argument("--out", default="results/charts")
    args = parser.parse_args(argv)
    numeric = {"path_cost_m", "nodes_expanded", "time_median_ms", "memory_peak_kib", "hops"}
    rows = []
    with open(args.results, encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            for key in numeric:
                row[key] = float(row[key]) if row[key] not in ("", None) else None
            rows.append(row)
    from .comparison import data_label
    for path in make_all(rows, args.out, data_label(rows[0].get("dataset_status")) if rows else ""):
        print(path)


if __name__ == "__main__":
    main()
