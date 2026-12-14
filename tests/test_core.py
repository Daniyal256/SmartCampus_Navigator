import copy
import math
import unittest
from pathlib import Path

from core.agent import NavigationAgent
from core.coordinates import geographic_to_local, node_position
from core.data_loader import load_campus, validate
from core.errors import DatasetError
from core.graph import WeightedGraph
from core.heuristics import euclidean
from algorithms import search


ROOT = Path(__file__).resolve().parents[1]


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.campus = load_campus(ROOT / "data/examples/synthetic_demo.json")

    def test_agent_and_legacy_facade_have_same_result_contract(self):
        agent = NavigationAgent(self.campus)
        self.assertIsInstance(self.campus, WeightedGraph)
        direct = agent.plan("gate", "parking", algorithm="bidirectional")
        legacy = search(self.campus, "gate", "parking", algorithm="bidirectional")
        self.assertEqual(direct.path, legacy.path)
        self.assertEqual(direct.distance_m, 160)
        self.assertEqual(set(direct.to_dict()), set(legacy.to_dict()))

    def test_agent_filters_are_per_request(self):
        agent = NavigationAgent(self.campus)
        before = copy.deepcopy(self.campus.data)
        self.assertFalse(agent.plan("gate", "parking", blocked_edges=["gate_junction"]).found)
        self.assertEqual(agent.plan("gate", "parking").distance_m, 160)
        self.assertEqual(self.campus.data, before)

    def test_3d_heuristic_uses_elevation_and_validator_enforces_bound(self):
        data = copy.deepcopy(self.campus.data)
        library = next(node for node in data["nodes"] if node["id"] == "library")
        library.update(elevation_m=12, floor=3)
        with self.assertRaises(DatasetError):
            validate(data)  # 40 m edges would be shorter than 3D straight line.
        for edge in data["edges"]:
            if "library" in (edge["from"], edge["to"]):
                edge["distance_m"] = 45
        campus = validate(data)
        positions = {key: node_position(node) for key, node in campus.nodes.items()}
        self.assertAlmostEqual(euclidean(positions, "library")("cafe"), math.hypot(40, 12))
        self.assertEqual(node_position(campus.nodes["gate"]), (0, 0, 0))
        self.assertEqual(NavigationAgent(campus).plan("cafe", "library").distance_m, 45)

    def test_projection_origin_axes_and_invalid_coordinates(self):
        origin = dict(origin_latitude=33.7, origin_longitude=73.0)
        self.assertEqual(geographic_to_local(33.7, 73.0, **origin), (0, 0, 0))
        x, y, z = geographic_to_local(33.701, 73.001, elevation_m=3.5, **origin)
        self.assertTrue(90 < x < 95 and 110 < y < 112)
        self.assertEqual(z, 3.5)
        for latitude in (math.nan, math.inf, 91, True):
            with self.assertRaises(ValueError):
                geographic_to_local(latitude, 73, **origin)


if __name__ == "__main__":
    unittest.main()
