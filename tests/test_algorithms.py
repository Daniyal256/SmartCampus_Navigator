import copy
import json
import math
import random
import unittest
from pathlib import Path

from algorithms import ALGORITHMS, SearchResult, search
from core.data_loader import DatasetError, load_campus, validate


ROOT = Path(__file__).resolve().parents[1]


def reference_distances(campus, blocked=(), avoid_stairs=False):
    """Independent all-pairs Floyd-Warshall oracle, for tests only."""
    ids = list(campus.nodes)
    costs = {(a, b): (0 if a == b else math.inf) for a in ids for b in ids}
    hops = dict(costs)
    for edge in campus.data["edges"]:
        if edge["id"] in blocked or (avoid_stairs and edge["stairs"]):
            continue
        a, b = edge["from"], edge["to"]
        costs[a, b] = costs[b, a] = edge["distance_m"]
        hops[a, b] = hops[b, a] = 1
    for middle in ids:
        for a in ids:
            for b in ids:
                costs[a, b] = min(costs[a, b], costs[a, middle] + costs[middle, b])
                hops[a, b] = min(hops[a, b], hops[a, middle] + hops[middle, b])
    return costs, hops


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.campus = load_campus(ROOT / "data/examples/synthetic_demo.json")

    def assert_valid_route(self, campus, result, blocked=(), avoid_stairs=False):
        self.assertIsInstance(result, SearchResult)
        self.assertGreaterEqual(result.elapsed_s, 0)
        self.assertEqual(result.nodes_expanded, len(result.expanded_order))
        self.assertTrue(all(node in campus.nodes for node in result.expanded_order))
        if not result.found:
            self.assertEqual(result.path, ())
            self.assertEqual(result.edge_ids, ())
            self.assertIsNone(result.distance_m)
            self.assertIsNone(result.hops)
            return
        self.assertEqual(result.path[0], result.start)
        self.assertEqual(result.path[-1], result.goal)
        self.assertEqual(len(result.path), len(set(result.path)))
        self.assertEqual(len(result.edge_ids), len(result.path) - 1)
        self.assertEqual(result.hops, len(result.edge_ids))
        edges = {edge["id"]: edge for edge in campus.data["edges"]}
        total = 0
        for a, b, edge_id in zip(result.path, result.path[1:], result.edge_ids):
            edge = edges[edge_id]
            self.assertEqual({a, b}, {edge["from"], edge["to"]})
            self.assertNotIn(edge_id, blocked)
            if avoid_stairs:
                self.assertFalse(edge["stairs"])
            total += edge["distance_m"]
        self.assertAlmostEqual(result.distance_m, total)

    def assert_matches_reference(self, campus, blocked=(), avoid_stairs=False):
        costs, hops = reference_distances(campus, blocked, avoid_stairs)
        for start in campus.nodes:
            for goal in campus.nodes:
                for algorithm in ALGORITHMS:
                    with self.subTest(start=start, goal=goal, algorithm=algorithm, blocked=blocked):
                        result = search(campus, start, goal, algorithm=algorithm,
                                        blocked_edges=blocked, avoid_stairs=avoid_stairs)
                        self.assert_valid_route(campus, result, blocked, avoid_stairs)
                        self.assertEqual(result.found, math.isfinite(costs[start, goal]))
                        if result.found and algorithm in ("ucs", "astar", "bidirectional"):
                            self.assertAlmostEqual(result.distance_m, costs[start, goal])
                        if result.found and algorithm == "bfs":
                            self.assertEqual(result.hops, hops[start, goal])

    def test_all_synthetic_pairs_and_algorithms_match_reference(self):
        self.assert_matches_reference(self.campus)

    def test_fewest_hops_can_have_a_longer_distance(self):
        for algorithm in ("bfs",):
            result = search(self.campus, "gate", "parking", algorithm=algorithm)
            self.assertEqual((result.hops, result.distance_m), (3, 170))
        for algorithm in ("ucs", "astar", "bidirectional"):
            result = search(self.campus, "gate", "parking", algorithm=algorithm)
            self.assertEqual((result.hops, result.distance_m), (4, 160))

    def test_closures_replan_without_using_blocked_edge(self):
        self.assert_matches_reference(self.campus, blocked=("library_parking",))
        for algorithm in ALGORITHMS:
            result = search(self.campus, "gate", "parking", algorithm=algorithm,
                            blocked_edges=("library_parking",))
            self.assertTrue(result.found)
            if algorithm != "dfs":
                self.assertEqual(result.distance_m, 170)

    def test_unreachable_destinations_after_closures(self):
        self.assert_matches_reference(self.campus, blocked=("gate_junction",))
        for algorithm in ALGORITHMS:
            result = search(self.campus, "gate", "parking", algorithm=algorithm,
                            blocked_edges=("gate_junction",))
            self.assertFalse(result.found)

    def test_all_connections_blocked(self):
        self.assert_matches_reference(self.campus,
                                      blocked=tuple(e["id"] for e in self.campus.data["edges"]))

    def test_stairs_filter_and_closure_together(self):
        self.assert_matches_reference(self.campus, avoid_stairs=True)
        self.assert_matches_reference(self.campus, blocked=("junction_ramp",), avoid_stairs=True)
        result = search(self.campus, "cafe", "library", avoid_stairs=True)
        self.assertEqual(result.distance_m, 120)
        self.assertNotIn("cafe_library_stairs", result.edge_ids)

    def test_same_start_and_goal(self):
        for algorithm in ALGORITHMS:
            result = search(self.campus, "gate", "gate", algorithm=algorithm,
                            blocked_edges=("gate_junction",))
            self.assertEqual(result.path, ("gate",))
            self.assertEqual(result.edge_ids, ())
            self.assertEqual(result.distance_m, 0)
            self.assertEqual(result.hops, 0)
            self.assertEqual(result.nodes_expanded, 0)

    def test_bad_requests_raise_instead_of_reporting_unreachable(self):
        for algorithm in ALGORITHMS:
            with self.assertRaises(ValueError):
                search(self.campus, "missing", "gate", algorithm=algorithm)
            with self.assertRaises(ValueError):
                search(self.campus, "gate", "missing", algorithm=algorithm)
            with self.assertRaises(DatasetError):
                search(self.campus, "gate", "gate", algorithm=algorithm, blocked_edges=("missing",))
        with self.assertRaises(ValueError):
            search(self.campus, "gate", "parking", algorithm="unknown")

    def test_weighted_search_improves_previously_discovered_routes(self):
        data = copy.deepcopy(self.campus.data)
        next(edge for edge in data["edges"] if edge["id"] == "junction_cafe")["distance_m"] = 200
        campus = validate(data)
        for algorithm in ("ucs", "astar", "bidirectional"):
            result = search(campus, "gate", "cafe", algorithm=algorithm)
            self.assertEqual(result.path, ("gate", "junction", "ramp", "library", "cafe"))
            self.assertEqual(result.distance_m, 160)
            # Isolate the goal so search drains the heap, including stale entries.
            failed = search(campus, "gate", "parking", algorithm=algorithm,
                            blocked_edges=("library_parking", "ramp_parking"))
            self.assertFalse(failed.found)
            if algorithm != "bidirectional":
                self.assertEqual(failed.expanded_order.count("cafe"), 1)

    def test_bidirectional_does_not_stop_at_first_connection(self):
        from algorithms.bidirectional import bidirectional

        graph = {
            "s": [("a", 1, "sa"), ("b", 50, "sb")],
            "a": [("s", 1, "sa"), ("t", 100, "at")],
            "b": [("s", 50, "sb"), ("t", 1, "bt")],
            "t": [("a", 100, "at"), ("b", 1, "bt")],
        }
        path, edges, _ = bidirectional(graph, "s", "t")
        self.assertEqual(path, ["s", "b", "t"])
        self.assertEqual(edges, ["sb", "bt"])
        reverse, reverse_edges, _ = bidirectional(graph, "t", "s")
        self.assertEqual(reverse, list(reversed(path)))
        self.assertEqual(reverse_edges, list(reversed(edges)))

    def test_heuristic_is_admissible_and_consistent_on_synthetic_graph(self):
        costs, _ = reference_distances(self.campus)
        for goal in self.campus.nodes:
            h = {node: math.dist(row["position_m"], self.campus.nodes[goal]["position_m"])
                 for node, row in self.campus.nodes.items()}
            self.assertEqual(h[goal], 0)
            for node in self.campus.nodes:
                self.assertLessEqual(h[node], costs[node, goal] + 1e-9)
            for a, neighbors in self.campus.adjacency().items():
                for b, distance, _ in neighbors:
                    self.assertLessEqual(h[a], distance + h[b] + 1e-9)

    def test_results_are_repeatable_serializable_and_do_not_mutate_campus(self):
        before = copy.deepcopy(self.campus.data)
        for algorithm in ALGORITHMS:
            first = search(self.campus, "gate", "parking", algorithm=algorithm)
            second = search(self.campus, "gate", "parking", algorithm=algorithm)
            self.assertEqual(first.path, second.path)
            self.assertEqual(first.expanded_order, second.expanded_order)
            serialized = json.loads(json.dumps(first.to_dict(), allow_nan=False))
            self.assertEqual(serialized["path"], list(first.path))
            self.assertEqual(serialized["nodes_expanded"], first.nodes_expanded)
            failed = search(self.campus, "gate", "parking", algorithm=algorithm,
                            blocked_edges=("gate_junction",))
            self.assertIsNone(json.loads(json.dumps(failed.to_dict(), allow_nan=False))["distance_m"])
        self.assertEqual(self.campus.data, before)

    def test_varied_graphs_against_independent_all_pairs_reference(self):
        # Different cycles, frontier widths, ties and disconnected components
        # catch mistakes hidden by one small campus layout.
        rng = random.Random(344)
        for case in range(5):
            data = copy.deepcopy(self.campus.data)
            data["nodes"] = [dict(id=f"n{i}", name=f"Node {i}", kind="junction",
                                  position_m=[i * 10, 0], source_ids=["synthetic_design"])
                             for i in range(9)]
            data["edges"] = []
            data["queries"] = []
            for i in range(9):
                for j in range(i + 1, 9):
                    if rng.random() < 0.3:
                        data["edges"].append(dict(
                            id=f"e{i}_{j}", name=f"Path {i}-{j}",
                            distance_m=(j - i) * 10 + rng.randint(0, 60),
                            stairs=False, accessibility="unknown", source_ids=["synthetic_design"],
                            **{"from": f"n{i}", "to": f"n{j}"}))
            with self.subTest(case=case):
                self.assert_matches_reference(validate(data))


if __name__ == "__main__":
    unittest.main()
