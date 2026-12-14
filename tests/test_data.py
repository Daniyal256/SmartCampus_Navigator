import copy
import json
import math
import unittest
from pathlib import Path

from core.data_loader import DatasetError, load_catalog, validate


ROOT = Path(__file__).resolve().parents[1]


class CampusDataTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "data/examples/synthetic_demo.json").read_text())

    def test_catalog_keeps_campuses_separate_and_unready(self):
        campuses = load_catalog(ROOT / "data/campuses.json")
        self.assertEqual(set(campuses), {"e9", "h11"})
        for campus in campuses.values():
            self.assertEqual(campus.nodes, {})
            self.assertTrue(campus.readiness_issues())

    def test_graph_is_undirected_and_counts_each_connection_once(self):
        campus = validate(self.data)
        graph = campus.adjacency()
        self.assertEqual(sum(map(len, graph.values())), 2 * len(self.data["edges"]))
        self.assertIn(("junction", 40, "gate_junction"), graph["gate"])
        self.assertIn(("gate", 40, "gate_junction"), graph["junction"])
        self.assertEqual(len(campus.connected_components()), 1)

    def test_blocking_is_bidirectional_and_does_not_mutate_data(self):
        campus = validate(self.data)
        before = copy.deepcopy(self.data)
        graph = campus.adjacency(blocked_edges=["gate_junction"])
        self.assertEqual(graph["gate"], [])
        self.assertNotIn("gate", [neighbor for neighbor, _, _ in graph["junction"]])
        self.assertEqual(campus.data, before)
        self.assertEqual(len(campus.adjacency()["gate"]), 1)

    def test_avoid_stairs_removes_only_stair_connections(self):
        graph = validate(self.data).adjacency(avoid_stairs=True)
        ids = {edge_id for neighbors in graph.values() for _, _, edge_id in neighbors}
        self.assertNotIn("cafe_library_stairs", ids)
        self.assertIn("ramp_library", ids)

    def test_unknown_closure_is_rejected(self):
        with self.assertRaises(DatasetError):
            validate(self.data).adjacency(blocked_edges=["typo"])

    def test_invalid_inputs_are_rejected(self):
        variants = []
        duplicate_node = copy.deepcopy(self.data)
        duplicate_node["nodes"].append(copy.deepcopy(duplicate_node["nodes"][0]))
        variants.append(duplicate_node)
        reversed_edge = copy.deepcopy(self.data)
        edge = copy.deepcopy(reversed_edge["edges"][0])
        edge.update(id="reverse_duplicate", **{"from": edge["to"], "to": edge["from"]})
        reversed_edge["edges"].append(edge)
        variants.append(reversed_edge)
        for field, value in [("to", "other_campus_node"), ("distance_m", 1),
                             ("distance_m", -1), ("distance_m", math.inf),
                             ("distance_m", True), ("stairs", "false"),
                             ("source_ids", ["missing_source"])]:
            modified = copy.deepcopy(self.data)
            modified["edges"][0][field] = value
            variants.append(modified)
        invalid_coordinate = copy.deepcopy(self.data)
        invalid_coordinate["nodes"][0]["position_m"] = [math.nan, 0]
        variants.append(invalid_coordinate)
        for index, data in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(DatasetError):
                validate(data)

    def test_disconnected_graph_is_valid_but_not_submission_ready(self):
        self.data["edges"] = [e for e in self.data["edges"] if e["id"] != "gate_junction"]
        campus = validate(self.data)
        self.assertEqual(len(campus.connected_components()), 2)
        self.assertIn("Walking graph must be nonempty and connected", campus.readiness_issues())

    def test_synthetic_data_cannot_be_marked_ready(self):
        self.assertIn("Dataset is a template or synthetic example", validate(self.data).readiness_issues())

    def test_decorative_scenery_does_not_change_walking_graph(self):
        with_scenery = validate(self.data).adjacency()
        self.data.pop("scenery")
        self.assertEqual(with_scenery, validate(self.data).adjacency())

    def test_synthetic_gate_sits_on_an_entrance_road(self):
        gate = next(node for node in self.data["nodes"] if node["kind"] == "gate")
        road = next(surface for surface in self.data["scenery"]["surfaces"]
                    if surface["id"] == "entrance_road")
        self.assertEqual(road["kind"], "road")
        xs, ys = zip(*road["footprint_m"])
        x, y = gate["position_m"]
        self.assertTrue(min(xs) < x < max(xs) and min(ys) < y < max(ys))

    def test_invalid_scenery_is_rejected(self):
        cases = []
        for color in ("red", "#zzzzzz", None):
            data = copy.deepcopy(self.data)
            data["scenery"]["cars"][0]["color"] = color
            cases.append(data)
        data = copy.deepcopy(self.data)
        data["scenery"]["surfaces"][0]["footprint_m"] = [[0,0],[2,2],[0,2],[2,0]]
        cases.append(data)
        data = copy.deepcopy(self.data)
        data["scenery"]["trees"][0]["position_m"] = [math.nan, 1]
        cases.append(data)
        for data in cases:
            with self.assertRaises(DatasetError):
                validate(data)


if __name__ == "__main__":
    unittest.main()
