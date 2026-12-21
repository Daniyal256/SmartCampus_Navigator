"""Independent verification of routes and per-algorithm comparison tables.

Verification uses NetworkX shortest-path routines on a graph that this module
filters itself from the raw campus edge records, so it does not reuse the
backend's adjacency/filter code or its search algorithms. NetworkX is used only
as a reference oracle, never as the project's search implementation.
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

import networkx as nx

from algorithms import ALGORITHMS

OPTIMAL_COST = {"ucs", "astar", "bidirectional"}   # must equal minimum distance
MIN_HOPS = {"bfs"}

DATA_LABELS = {"collected": "", "template": " (draft data, survey pending)", "synthetic": " (synthetic data)"}


def data_label(status):
    """Suffix for chart titles/captions so draft or invented data is never mistaken for survey data."""
    return DATA_LABELS.get(status, f" ({status} data)")                                  # must equal minimum hop count
TOLERANCE_M = 1e-6


def allowed_edges(campus, scenario):
    """Edge records usable under the scenario's closures and access policy."""
    blocked = set(scenario.blocked_edges)
    out = []
    for edge in campus.data["edges"]:
        if edge["id"] in blocked:
            continue
        if (scenario.avoid_stairs or scenario.require_step_free) and edge["stairs"]:
            continue
        if scenario.require_step_free and edge.get("accessibility") != "verified_step_free":
            continue
        out.append(edge)
    return out


def reference_graph(campus, scenario):
    graph = nx.Graph()
    graph.add_nodes_from(campus.nodes)
    for edge in allowed_edges(campus, scenario):
        graph.add_edge(edge["from"], edge["to"], weight=edge["distance_m"], id=edge["id"])
    return graph


def reference(campus, scenario):
    """(min_cost_m, min_hops) or (None, None) when the goal is unreachable."""
    graph = reference_graph(campus, scenario)
    try:
        cost = nx.dijkstra_path_length(graph, scenario.start, scenario.goal, weight="weight")
        hops = nx.shortest_path_length(graph, scenario.start, scenario.goal)
    except nx.NetworkXNoPath:
        return None, None
    return cost, hops


def check_route(campus, scenario, result):
    """List of problems with a returned route (empty list means valid)."""
    problems = []
    if not result.found:
        if result.path or result.edge_ids:
            problems.append("unreachable result carries a path")
        return problems
    path, edge_ids = result.path, result.edge_ids
    if path[0] != scenario.start or path[-1] != scenario.goal:
        problems.append("path endpoints do not match the request")
    if len(edge_ids) != len(path) - 1:
        problems.append("edge count does not match node count")
    if len(set(path)) != len(path):
        problems.append("path revisits a location")
    usable = {edge["id"]: edge for edge in allowed_edges(campus, scenario)}
    total = 0.0
    for a, b, edge_id in zip(path, path[1:], edge_ids):
        edge = usable.get(edge_id)
        if edge is None:
            problems.append(f"edge {edge_id} is blocked, filtered or unknown")
            continue
        if {edge["from"], edge["to"]} != {a, b}:
            problems.append(f"edge {edge_id} does not join {a} and {b}")
        total += edge["distance_m"]
    if not math.isclose(total, result.distance_m, abs_tol=TOLERANCE_M):
        problems.append(f"reported cost {result.distance_m} != edge sum {total}")
    return problems


def verify(campus, measurement):
    """Return verification columns to merge into a benchmark row."""
    scenario, result, algorithm = measurement.scenario, measurement.result, measurement.algorithm
    ref_cost, ref_hops = reference(campus, scenario)
    problems = check_route(campus, scenario, result)
    if (ref_cost is None) == result.found:
        problems.append("reachability disagrees with reference")
    status = "unreachable" if ref_cost is None else "valid"
    if result.found and ref_cost is not None:
        if algorithm in OPTIMAL_COST:
            if math.isclose(result.distance_m, ref_cost, abs_tol=TOLERANCE_M):
                status = "optimal"
            else:
                problems.append(f"cost {result.distance_m} is not optimal ({ref_cost})")
        elif algorithm in MIN_HOPS:
            if result.hops == ref_hops:
                status = "min_hops"
            else:
                problems.append(f"hops {result.hops} is not minimal ({ref_hops})")
    ratio = (result.distance_m / ref_cost) if result.found and ref_cost else (1.0 if result.found else None)
    return {
        "reference_cost_m": round(ref_cost, 3) if ref_cost is not None else None,
        "reference_hops": ref_hops,
        "cost_ratio": round(ratio, 4) if ratio is not None else None,
        "is_shortest": bool(result.found and ref_cost is not None
                            and math.isclose(result.distance_m, ref_cost, abs_tol=TOLERANCE_M)),
        "verification": "FAIL: " + "; ".join(problems) if problems else status,
    }


def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def summarize(rows):
    """Aggregate benchmark rows into one comparison row per algorithm."""
    by_alg = defaultdict(list)
    for row in rows:
        by_alg[row["algorithm"]].append(row)
    summary = []
    for algorithm in ALGORITHMS:
        group = by_alg.get(algorithm, [])
        if not group:
            continue
        found = [r for r in group if r["found"]]
        routed = [r for r in found if r["hops"]]          # exclude start == goal
        summary.append({
            "algorithm": algorithm,
            "queries": len(group),
            "routes_found": len(found),
            "shortest_routes": sum(1 for r in found if r["is_shortest"]),
            "verification_failures": sum(1 for r in group if str(r["verification"]).startswith("FAIL")),
            "mean_path_cost_m": _round(_mean(r["path_cost_m"] for r in routed), 2),
            "mean_cost_ratio": _round(_mean(r["cost_ratio"] for r in routed), 4),
            "max_cost_ratio": _round(max((r["cost_ratio"] for r in routed), default=None), 4),
            "mean_hops": _round(_mean(r["hops"] for r in routed), 2),
            "mean_nodes_expanded": _round(_mean(r["nodes_expanded"] for r in group), 2),
            "mean_unique_expanded": _round(_mean(r["unique_nodes_expanded"] for r in group), 2),
            "mean_time_median_ms": _round(_mean(r["time_median_ms"] for r in group), 5),
            "mean_plan_median_ms": _round(_mean(r["plan_median_ms"] for r in group), 5),
            "mean_memory_peak_kib": _round(_mean(r["memory_peak_kib"] for r in group), 3),
            "max_memory_peak_kib": _round(max(r["memory_peak_kib"] for r in group), 3),
        })
    return summary


def _round(value, digits):
    return round(value, digits) if value is not None else None


def pivot(rows, metric):
    """Per-query table: one row per query, one column per algorithm."""
    table, order = {}, []
    for row in rows:
        key = row["query_id"]
        if key not in table:
            table[key] = {"query_id": key, "category": row["category"]}
            order.append(key)
        table[key][row["algorithm"]] = row[metric]
    return [table[key] for key in order]


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})


LABELS = {"bfs": "BFS", "dfs": "DFS", "ucs": "UCS", "astar": "A*", "bidirectional": "Bidirectional"}


def latex_summary(summary, caption, label):
    """IEEE-ready LaTeX table of the per-algorithm summary."""
    def fmt(value, digits):
        return "--" if value is None else f"{value:.{digits}f}"
    lines = [
        "\\begin{table}[!t]", "\\centering", f"\\caption{{{caption}}}", f"\\label{{{label}}}",
        "\\resizebox{\\columnwidth}{!}{%", "\\begin{tabular}{lrrrrrr}", "\\hline",
        "Algorithm & Found & Shortest & Cost ratio & Expanded & Time ($\\mu$s) & Peak (KiB) \\\\",
        "\\hline",
    ]
    for row in summary:
        lines.append(
            f"{LABELS[row['algorithm']]} & {row['routes_found']}/{row['queries']} & "
            f"{row['shortest_routes']} & {fmt(row['mean_cost_ratio'], 3)} & "
            f"{fmt(row['mean_nodes_expanded'], 1)} & {fmt(row['mean_time_median_ms'] * 1000, 1)} & "
            f"{fmt(row['mean_memory_peak_kib'], 2)} \\\\")
    lines += ["\\hline", "\\end{tabular}}", "\\end{table}", ""]
    return "\n".join(lines)


def markdown_summary(summary):
    header = ("| Algorithm | Found | Shortest | Mean cost ratio | Max cost ratio | Mean expanded | "
              "Mean time (µs) | Mean peak memory (KiB) |")
    lines = [header, "|" + "---|" * 8]
    for row in summary:
        lines.append(
            f"| {LABELS[row['algorithm']]} | {row['routes_found']}/{row['queries']} | {row['shortest_routes']} | "
            f"{row['mean_cost_ratio']} | {row['max_cost_ratio']} | {row['mean_nodes_expanded']} | "
            f"{row['mean_time_median_ms'] * 1000:.1f} | {row['mean_memory_peak_kib']} |")
    return "\n".join(lines)


MACRO_NAMES = {"bfs": "Bfs", "dfs": "Dfs", "ucs": "Ucs", "astar": "Astar", "bidirectional": "Bidir"}


def esc_latex(text):
    return str(text).replace("\\", "/").replace("_", "\\_").replace("&", "\\&").replace("%", "\\%").replace("|", "--")


def latex_macros(summary, info):
    """\\newcommand definitions so report prose updates when the benchmark is re-run."""
    esc = esc_latex
    lines = ["% Generated by evaluation/benchmark.py - do not edit by hand.",
             f"\\newcommand{{\\EvalDataset}}{{{esc(info['campus_name'])}}}",
             f"\\newcommand{{\\EvalDatasetStatus}}{{{esc(info['dataset_status'])}}}",
             f"\\newcommand{{\\EvalLocations}}{{{info['locations']}}}",
             f"\\newcommand{{\\EvalConnections}}{{{info['connections']}}}",
             f"\\newcommand{{\\EvalQueries}}{{{info['queries']}}}",
             f"\\newcommand{{\\EvalRuns}}{{{info['runs']}}}",
             f"\\newcommand{{\\EvalRepeats}}{{{info['repeats']}}}",
             f"\\newcommand{{\\EvalWarmup}}{{{info['warmup']}}}",
             f"\\newcommand{{\\EvalPython}}{{{esc(info['implementation'])} {esc(info['python'])}}}",
             f"\\newcommand{{\\EvalPlatform}}{{{esc(info['platform'])}}}"]
    by_alg = {row["algorithm"]: row for row in summary}
    for algorithm, row in by_alg.items():
        name = MACRO_NAMES[algorithm]
        values = {
            "Found": f"{row['routes_found']}/{row['queries']}",
            "Shortest": row["shortest_routes"],
            "CostRatio": f"{row['mean_cost_ratio']:.3f}",
            "MaxCostRatio": f"{row['max_cost_ratio']:.2f}",
            "Expanded": f"{row['mean_nodes_expanded']:.1f}",
            "TimeUs": f"{row['mean_time_median_ms'] * 1000:.1f}",
            "MemKiB": f"{row['mean_memory_peak_kib']:.2f}",
        }
        for key, value in values.items():
            lines.append(f"\\newcommand{{\\Eval{key}{name}}}{{{value}}}")
    if "ucs" in by_alg and "astar" in by_alg and by_alg["ucs"]["mean_nodes_expanded"]:
        saving = 100 * (1 - by_alg["astar"]["mean_nodes_expanded"] / by_alg["ucs"]["mean_nodes_expanded"])
        lines.append(f"\\newcommand{{\\EvalAstarSaving}}{{{saving:.0f}}}")
    return "\n".join(lines) + "\n"
