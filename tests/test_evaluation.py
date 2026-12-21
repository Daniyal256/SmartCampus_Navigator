"""Member 3: evaluation pipeline, independent verification and system tests.

Covers the benchmark dataset/scenarios, metric measurement, NetworkX reference
verification, comparison outputs, the 2D graph and end-to-end behaviour of
blocked paths, replanning, accessibility filtering and no-route cases.
(Member 1's backend consumer-contract tests live in tests/test_integration.py.)
"""

import csv
import filecmp
import json
import tracemalloc
from dataclasses import replace
from pathlib import Path

import matplotlib
import networkx as nx
import pytest

matplotlib.use("Agg")

from algorithms import ALGORITHMS  # noqa: E402
from core.agent import NavigationAgent  # noqa: E402
from core.data_loader import load_campus  # noqa: E402
from evaluation import benchmark, comparison  # noqa: E402
from evaluation.metrics import Scenario, load_scenarios, measure, scenarios_from_campus  # noqa: E402
from evaluation.synthetic_campus import write_bundle  # noqa: E402
from visualization.graph_2d import draw_route  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/examples/synthetic_benchmark"
SCENARIOS = ROOT / "evaluation/scenarios/synthetic_benchmark.csv"
WEIGHTED = ("ucs", "astar", "bidirectional")


@pytest.fixture(scope="module")
def campus():
    return load_campus(DATASET)


@pytest.fixture(scope="module")
def scenarios(campus):
    return load_scenarios(SCENARIOS, campus)


@pytest.fixture(scope="module")
def rows(campus, scenarios):
    return benchmark.run(campus, scenarios, repeats=3, warmup=1)


def edge_map(campus):
    return {edge["id"]: edge for edge in campus.data["edges"]}


# --- Dataset and scenarios -------------------------------------------------

def test_benchmark_dataset_meets_assignment_scale(campus):
    assert len(campus.nodes) >= 25
    assert len(campus.data["edges"]) >= 40
    assert len(campus.connected_components()) == 1
    assert campus.data["status"] == "synthetic"     # must never be reported as real data
    assert any(edge["stairs"] for edge in campus.data["edges"])
    assert {node.get("floor", 0) for node in campus.nodes.values()} >= {0, 1, 2}


def test_bundle_generation_is_deterministic(tmp_path):
    write_bundle(tmp_path)
    for name in ("locations.csv", "connections.csv", "test_queries.csv", "metadata.json"):
        assert filecmp.cmp(tmp_path / name, DATASET / name, shallow=False), name


def test_scenarios_cover_required_cases(scenarios):
    assert len(scenarios) >= 10
    categories = {s.category for s in scenarios}
    assert {"short", "long", "blocked", "accessibility", "unreachable", "edge_case"} <= categories
    assert any(s.require_step_free for s in scenarios) and any(s.avoid_stairs for s in scenarios)
    assert any(len(s.blocked_edges) > 1 for s in scenarios)


@pytest.mark.parametrize("body, message", [
    ("Q1,gate,nowhere,,false,false", "unknown location"),
    ("Q1,gate,library,not_an_edge,false,false", "unknown blocked edges"),
    ("Q1,gate,library,,maybe,false", "expected true/false"),
    ("Q1,gate,library,,false,false\nQ1,gate,cafeteria,,false,false", "duplicated"),
])
def test_scenario_loader_rejects_bad_rows(tmp_path, campus, body, message):
    path = tmp_path / "s.csv"
    path.write_text("query_id,start,goal,blocked_edges,avoid_stairs,require_step_free\n" + body + "\n")
    with pytest.raises(ValueError, match=message):
        load_scenarios(path, campus)


def test_fallback_scenarios_use_dataset_queries(campus):
    fallback = scenarios_from_campus(campus)
    assert [s.query_id for s in fallback] == [q["id"] for q in campus.data["queries"]]
    assert all(not s.blocked_edges and not s.avoid_stairs for s in fallback)


# --- Metrics ----------------------------------------------------------------

def test_measure_records_all_four_metrics(campus, scenarios):
    m = measure(campus, scenarios[1], "astar", repeats=5, warmup=1)
    row = m.row()
    assert row["timing_repeats"] == 5 and len(m.times_s) == 5
    assert row["path_cost_m"] > 0 and row["nodes_expanded"] > 0
    assert row["time_median_ms"] > 0 and row["time_min_ms"] <= row["time_median_ms"]
    assert row["memory_peak_kib"] > 0
    expected = NavigationAgent(campus).plan(scenarios[1].start, scenarios[1].goal, algorithm="astar")
    assert row["path"] == " > ".join(expected.path)


def test_memory_measurement_respects_existing_tracing(campus, scenarios):
    tracemalloc.start()
    try:
        measure(campus, scenarios[0], "bfs", repeats=1, warmup=0)
        assert tracemalloc.is_tracing()
    finally:
        tracemalloc.stop()
    measure(campus, scenarios[0], "bfs", repeats=1, warmup=0)
    assert not tracemalloc.is_tracing()


def test_measure_rejects_zero_repeats(campus, scenarios):
    with pytest.raises(ValueError):
        measure(campus, scenarios[0], "bfs", repeats=0)


# --- Independent verification -------------------------------------------------

def test_every_benchmark_run_passes_verification(rows, scenarios):
    assert len(rows) == len(scenarios) * len(ALGORITHMS)
    failures = [r for r in rows if str(r["verification"]).startswith("FAIL")]
    assert not failures, failures[:3]


def test_weighted_algorithms_are_optimal_and_bfs_minimises_hops(rows):
    for row in rows:
        if not row["found"]:
            assert row["verification"] == "unreachable"
        elif row["algorithm"] in WEIGHTED:
            assert row["is_shortest"] and row["cost_ratio"] == 1.0
        elif row["algorithm"] == "bfs":
            assert row["hops"] == row["reference_hops"]
        else:
            assert row["cost_ratio"] >= 1.0


def test_verification_detects_a_suboptimal_or_illegal_route(campus, scenarios):
    base = next(s for s in scenarios if s.query_id == "S04")
    good = measure(campus, base, "ucs", repeats=1, warmup=0)
    bfs_route = NavigationAgent(campus).plan(base.start, base.goal, algorithm="bfs")
    assert bfs_route.distance_m > good.result.distance_m
    # Pretend UCS returned the (longer) BFS route: must be flagged as not optimal.
    tampered = replace(good, result=replace(bfs_route, algorithm="ucs"))
    assert "not optimal" in comparison.verify(campus, tampered)["verification"]
    # A route using a closed edge must be flagged even if its cost is right.
    closed = Scenario("X", base.start, base.goal, blocked_edges=(good.result.edge_ids[0],))
    illegal = replace(good, scenario=closed)
    assert "blocked, filtered or unknown" in comparison.verify(campus, illegal)["verification"]


def test_reference_reports_unreachable_destination(campus, scenarios):
    s16 = next(s for s in scenarios if s.query_id == "S16")
    assert comparison.reference(campus, s16) == (None, None)


def test_summary_and_pivots(rows, scenarios):
    summary = {r["algorithm"]: r for r in comparison.summarize(rows)}
    assert list(summary) == list(ALGORITHMS)
    for algorithm in WEIGHTED:
        assert summary[algorithm]["mean_cost_ratio"] == 1.0
        assert summary[algorithm]["shortest_routes"] == summary[algorithm]["routes_found"]
    assert summary["dfs"]["mean_cost_ratio"] >= 1.0
    table = comparison.pivot(rows, "nodes_expanded")
    assert len(table) == len(scenarios) and set(ALGORITHMS) <= set(table[0])
    assert "\\begin{tabular}" in comparison.latex_summary(list(summary.values()), "c", "l")


def test_benchmark_cli_writes_every_output(tmp_path):
    out = tmp_path / "results"
    assert benchmark.main(["--dataset", str(DATASET), "--repeats", "2", "--warmup", "0",
                           "--out", str(out), "--quiet"]) == 0
    for name in ("benchmark_results.csv", "algorithm_comparison.csv", "algorithm_comparison.md",
                 "algorithm_comparison.tex", "run_info.json"):
        assert (out / name).stat().st_size > 0, name
    for metric in benchmark.METRIC_TABLES:
        assert (out / "tables" / f"{metric}_by_query.csv").exists()
    for chart in ("path_cost", "expanded_nodes", "execution_time", "memory", "overview"):
        assert (out / "charts" / f"{chart}.png").stat().st_size > 10_000, chart
    with (out / "benchmark_results.csv").open() as handle:
        written = list(csv.DictReader(handle))
    assert len(written) == 17 * 5
    info = json.loads((out / "run_info.json").read_text())
    assert info["dataset_status"] == "synthetic" and info["repeats"] == 2


# --- System behaviour: blocking, replanning, accessibility, no route -----------

@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_blocked_edges_are_never_used_and_replanning_recovers(campus, algorithm):
    agent = NavigationAgent(campus)
    before = agent.plan("parking_a", "b_lab_2", algorithm=algorithm)
    blocked = ("lawn_ne__b_entrance",)
    after = agent.plan("parking_a", "b_lab_2", algorithm=algorithm, blocked_edges=blocked)
    assert after.found and not set(after.edge_ids) & set(blocked)
    if algorithm in WEIGHTED:
        assert after.distance_m >= before.distance_m
    reopened = agent.plan("parking_a", "b_lab_2", algorithm=algorithm)
    assert reopened.path == before.path        # no closure state leaks between requests


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_accessibility_filters(campus, algorithm):
    edges = edge_map(campus)
    agent = NavigationAgent(campus)
    no_stairs = agent.plan("east_gate", "a_lab_1", algorithm=algorithm, avoid_stairs=True)
    assert no_stairs.found and not any(edges[e]["stairs"] for e in no_stairs.edge_ids)
    step_free = agent.plan("parking_a", "b_lab_2", algorithm=algorithm, require_step_free=True)
    assert step_free.found
    assert all(edges[e]["accessibility"] == "verified_step_free" for e in step_free.edge_ids)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_unreachable_and_same_location(campus, algorithm):
    agent = NavigationAgent(campus)
    none = agent.plan("sports_ground", "library", algorithm=algorithm,
                      blocked_edges=("cafe_terrace__sports_ground",))
    assert not none.found and none.path == () and none.distance_m is None
    same = agent.plan("cafeteria", "cafeteria", algorithm=algorithm)
    assert same.found and same.path == ("cafeteria",) and same.distance_m == 0


def test_weighted_costs_match_networkx_for_all_pairs(campus):
    """Independent all-pairs check of minimum cost on the benchmark graph."""
    graph = comparison.reference_graph(campus, Scenario("all", "gate", "gate"))
    lengths = dict(nx.all_pairs_dijkstra_path_length(graph, weight="weight"))
    agent = NavigationAgent(campus)
    nodes = sorted(campus.nodes)
    for start in nodes[::3]:
        for goal in nodes:
            for algorithm in WEIGHTED:
                result = agent.plan(start, goal, algorithm=algorithm)
                assert result.distance_m == pytest.approx(lengths[start][goal]), (start, goal, algorithm)


# --- 2D visualization -------------------------------------------------------------

def test_2d_graph_draws_routes_closures_and_no_route(campus, tmp_path):
    agent = NavigationAgent(campus)
    blocked = ("lawn_ne__b_entrance",)
    results = [agent.plan("parking_a", "b_lab_2", algorithm=a, blocked_edges=blocked) for a in ALGORITHMS]
    fig = draw_route(campus, results, blocked_edges=blocked)
    legend = [t.get_text() for t in fig.axes[0].get_legend().get_texts()]
    assert any(text.startswith("A*:") for text in legend) and "Closed path" in legend
    fig.savefig(tmp_path / "route.png")
    assert (tmp_path / "route.png").stat().st_size > 10_000
    unreachable = agent.plan("sports_ground", "library", blocked_edges=("cafe_terrace__sports_ground",))
    fig = draw_route(campus, unreachable, blocked_edges=("cafe_terrace__sports_ground",))
    assert any("no route" in t.get_text() for t in fig.axes[0].get_legend().get_texts())
    assert draw_route(campus) is not None       # graph only, no route
    matplotlib.pyplot.close("all")


# --- Member 2's E-9 draft dataset ----------------------------------------------------

E9 = ROOT / "data/campuses/e9"
E9_SCENARIOS = ROOT / "evaluation/scenarios/e9.csv"


@pytest.fixture(scope="module")
def e9():
    return load_campus(E9)


@pytest.fixture(scope="module")
def e9_rows(e9):
    return benchmark.run(e9, load_scenarios(E9_SCENARIOS, e9), repeats=2, warmup=0)


def test_e9_scenarios_include_member2_queries_and_required_cases(e9):
    scenarios = load_scenarios(E9_SCENARIOS, e9)
    by_id = {s.query_id: s for s in scenarios}
    dataset_pairs = {(q["start"], q["goal"]) for q in e9.data["queries"]}
    assert dataset_pairs <= {(s.start, s.goal) for s in scenarios if not s.blocked_edges}
    assert len(scenarios) >= 10 and len(e9.nodes) >= 25 and len(e9.data["edges"]) >= 40
    assert by_id["B01"].blocked_edges == ("E05",) and by_id["B02"].blocked_edges == ("E54",)


def test_e9_every_run_verifies_against_networkx(e9_rows):
    assert len(e9_rows) == 18 * len(ALGORITHMS)
    assert not [r for r in e9_rows if str(r["verification"]).startswith("FAIL")]


def test_e9_expected_outcomes(e9_rows):
    rows = {(r["query_id"], r["algorithm"]): r for r in e9_rows}
    for algorithm in ALGORITHMS:
        for query in ("B02", "B06", "A01"):          # isolation, all flagged closed, no verified edges
            assert not rows[(query, algorithm)]["found"], (query, algorithm)
    assert rows[("Q01", "ucs")]["path_cost_m"] == pytest.approx(77.244)       # Member 2 handoff value
    assert rows[("B01", "ucs")]["path_cost_m"] == pytest.approx(146.23)       # E05 closed detour
    assert rows[("Q08", "bfs")]["path_cost_m"] > rows[("Q08", "ucs")]["path_cost_m"]
    assert rows[("Q08", "bfs")]["hops"] < rows[("Q08", "ucs")]["hops"]
