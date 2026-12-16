"""Synthetic policy and replanning checks; no physical access claims."""

import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

from algorithms import ALGORITHMS, search
from core.accessibility import available_edges
from core.agent import NavigationAgent
from core.data_loader import load_campus
from core.errors import DatasetError


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/examples/synthetic_accessibility.json"


def reference(campus, allowed_ids):
    """Independent Floyd-Warshall costs/hops on an explicitly selected edge set."""
    nodes = list(campus.nodes)
    costs = {(a, b): (0 if a == b else math.inf) for a in nodes for b in nodes}
    hops = dict(costs)
    for edge in campus.data["edges"]:
        if edge["id"] in allowed_ids:
            a, b = edge["from"], edge["to"]
            costs[a, b] = costs[b, a] = edge["distance_m"]
            hops[a, b] = hops[b, a] = 1
    for k in nodes:
        for a in nodes:
            for b in nodes:
                costs[a, b] = min(costs[a, b], costs[a, k] + costs[k, b])
                hops[a, b] = min(hops[a, b], hops[a, k] + hops[k, b])
    return costs, hops


class AccessibilityReplanningTests(unittest.TestCase):
    def setUp(self):
        self.campus = load_campus(FIXTURE)
        self.agent = NavigationAgent(self.campus)
        self.edges = {edge["id"]: edge for edge in self.campus.data["edges"]}

    def test_known_policy_outcomes(self):
        scenarios = [({}, 17), ({"avoid_stairs": True}, 17),
                     ({"require_step_free": True}, 30),
                     ({"blocked_edges": ["unknown_lift"]}, 20),
                     ({"blocked_edges": ["unknown_lift", "non_step_free_lift"]}, 28),
                     ({"blocked_edges": ["unknown_lift", "non_step_free_lift"], "avoid_stairs": True}, 30),
                     ({"blocked_edges": ["vertical_ramp"], "require_step_free": True}, None)]
        for algorithm in ("ucs", "astar", "bidirectional"):
            for options, expected in scenarios:
                with self.subTest(algorithm=algorithm, options=options):
                    result = self.agent.plan("lab_ground", "lab_upper", algorithm=algorithm, **options)
                    self.assertEqual(result.distance_m, expected)
                    self.assertEqual(result.found, expected is not None)

    def test_all_algorithms_all_pairs_against_filtered_reference(self):
        all_ids = set(self.edges)
        stair = {"vertical_stairs"}
        strict = {"vertical_stairs", "unknown_lift", "non_step_free_lift"}
        scenarios = [({}, all_ids), ({"avoid_stairs": True}, all_ids - stair),
                     ({"require_step_free": True}, all_ids - strict),
                     ({"avoid_stairs": True, "require_step_free": True}, all_ids - strict),
                     ({"blocked_edges": ["unknown_lift"]}, all_ids - {"unknown_lift"}),
                     ({"require_step_free": True, "blocked_edges": ["vertical_ramp"]}, all_ids - strict - {"vertical_ramp"}),
                     ({"blocked_edges": list(all_ids)}, set())]
        for options, allowed in scenarios:
            costs, hops = reference(self.campus, allowed)
            for start in self.campus.nodes:
                for goal in self.campus.nodes:
                    for algorithm in ALGORITHMS:
                        with self.subTest(options=options, start=start, goal=goal, algorithm=algorithm):
                            result = self.agent.plan(start, goal, algorithm=algorithm, **options)
                            self.assertEqual(result.found, math.isfinite(costs[start, goal]))
                            if not result.found:
                                self.assertEqual(result.path, ())
                                self.assertEqual(result.edge_ids, ())
                                self.assertIsNone(result.distance_m)
                                self.assertIsNone(result.hops)
                                continue
                            self.assertEqual((result.path[0], result.path[-1]), (start, goal))
                            self.assertEqual(len(result.path), len(set(result.path)))
                            self.assertEqual(len(result.edge_ids), len(result.path) - 1)
                            self.assertTrue(set(result.edge_ids) <= allowed)
                            distance = 0
                            for a, b, edge_id in zip(result.path, result.path[1:], result.edge_ids):
                                edge = self.edges[edge_id]
                                self.assertEqual({a, b}, {edge["from"], edge["to"]})
                                distance += edge["distance_m"]
                            self.assertEqual(result.distance_m, distance)
                            if algorithm in ("ucs", "astar", "bidirectional"):
                                self.assertEqual(result.distance_m, costs[start, goal])
                            elif algorithm == "bfs":
                                self.assertEqual(result.hops, hops[start, goal])

    def test_repeated_closing_reopening_and_toggle_restores_routes(self):
        before = copy.deepcopy(self.campus.data)
        for algorithm in ALGORITHMS:
            initial = self.agent.plan("lab_ground", "lab_upper", algorithm=algorithm)
            snapshot = initial.to_dict()
            self.agent.plan("lab_ground", "lab_upper", algorithm=algorithm, avoid_stairs=True)
            blocked = self.agent.plan("lab_ground", "lab_upper", algorithm=algorithm,
                                      require_step_free=True, blocked_edges=["vertical_ramp"])
            self.assertFalse(blocked.found)
            redundant = self.agent.plan("lab_ground", "lab_upper", require_step_free=True,
                                         blocked_edges=["vertical_stairs"])
            self.assertEqual(redundant.distance_m, 30)
            restored = self.agent.plan("lab_ground", "lab_upper", algorithm=algorithm)
            self.assertEqual((restored.path, restored.edge_ids, restored.distance_m),
                             (initial.path, initial.edge_ids, initial.distance_m))
            self.assertEqual(initial.to_dict(), snapshot)
        self.assertEqual(self.campus.data, before)

    def test_agents_and_campuses_do_not_share_closures(self):
        other = NavigationAgent(load_campus(FIXTURE))
        failed = self.agent.plan("lab_ground", "lab_upper", require_step_free=True,
                                  blocked_edges=["vertical_ramp"])
        self.assertFalse(failed.found)
        self.assertEqual(other.plan("lab_ground", "lab_upper").distance_m, 17)
        self.assertEqual(self.agent.plan("lab_ground", "lab_upper").distance_m, 17)

    def test_closures_remove_both_directions_before_search(self):
        graph = self.campus.adjacency(blocked_edges=["unknown_lift"])
        self.assertNotIn("unknown_lift", [eid for _, _, eid in graph["lab_ground"]])
        self.assertNotIn("unknown_lift", [eid for _, _, eid in graph["ramp_upper"]])
        for algorithm in ALGORITHMS:
            for start, goal in (("lab_ground", "lab_upper"), ("lab_upper", "lab_ground")):
                result = self.agent.plan(start, goal, algorithm=algorithm, blocked_edges=["unknown_lift"])
                self.assertNotIn("unknown_lift", result.edge_ids)

    def test_generators_duplicates_and_empty_closure_sets(self):
        options = [[], (), set(), iter(())]
        for blocked in options:
            self.assertEqual(self.agent.plan("lab_ground", "lab_upper", blocked_edges=blocked).distance_m, 17)
        for blocked in [["unknown_lift"]*2, {"unknown_lift"}, (x for x in ["unknown_lift"])]:
            self.assertEqual(self.agent.plan("lab_ground", "lab_upper", blocked_edges=blocked).distance_m, 20)
        filtered = available_edges(iter(self.campus.data["edges"]), require_step_free=True)
        self.assertEqual({e["id"] for e in filtered}, set(self.edges) - {"vertical_stairs", "unknown_lift", "non_step_free_lift"})

    def test_invalid_closures_raise_clear_errors_even_for_same_endpoint(self):
        cases = ["unknown_lift", b"unknown_lift", None, 1, {"unknown_lift": True},
                 [None], [1], [[]], [{}], [""], [" "], ["missing"]]
        for algorithm in ALGORITHMS:
            for blocked in cases:
                with self.subTest(algorithm=algorithm, blocked=blocked), self.assertRaises(DatasetError):
                    self.agent.plan("lab_ground", "lab_ground", algorithm=algorithm,
                                    blocked_edges=blocked, require_step_free=True)
        self.assertEqual(self.agent.plan("lab_ground", "lab_upper").distance_m, 17)

    def test_flags_must_be_real_booleans(self):
        for key in ("avoid_stairs", "require_step_free"):
            for value in ("false", "true", 0, 1, None, [], {}):
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, key):
                    self.agent.plan("lab_ground", "lab_upper", **{key: value})

    def test_bad_algorithm_and_endpoint_types_raise_value_errors(self):
        for value in ([], {}, None, 1):
            with self.assertRaises(ValueError):
                self.agent.plan("lab_ground", "lab_upper", algorithm=value)
            with self.assertRaises(ValueError):
                self.agent.plan(value, "lab_upper")
            with self.assertRaises(ValueError):
                self.agent.plan("lab_ground", value)

    def test_facade_and_cli_use_same_policy_and_result_schema(self):
        direct = self.agent.plan("lab_ground", "lab_upper", require_step_free=True)
        facade = search(self.campus, "lab_ground", "lab_upper", require_step_free=True)
        self.assertEqual(direct.path, facade.path)
        baseline = self.agent.plan("lab_ground", "lab_upper")
        self.assertEqual(set(direct.to_dict()), set(baseline.to_dict()))

        def run(*args):
            return subprocess.run([sys.executable, "-m", "cli", "--dataset", str(FIXTURE), *args],
                                  cwd=ROOT, capture_output=True, text=True)
        route = ["--start", "lab_ground", "--goal", "lab_upper"]
        result = run(*route, "--require-step-free")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)[0]["distance_m"], 30)
        failed = run(*route, "--require-step-free", "--block", "vertical_ramp")
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertFalse(json.loads(failed.stdout)[0]["found"])
        self.assertEqual(run(*route, "--require-step-free", "--block", "missing").returncode, 2)
        self.assertEqual(run("--require-step-free").returncode, 2)


if __name__ == "__main__":
    unittest.main()
