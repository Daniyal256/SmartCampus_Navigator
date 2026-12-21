"""Contracts between the E-9 agent, the schematic graph and the Three.js map."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from algorithms import ALGORITHMS
from core.agent import NavigationAgent
from core.coordinates import node_position
from frontend.campus_data import E9, load_e9
from frontend.viewer_3d import MODEL, PUBLIC, route_payload, world
from visualization.route_geometry import load_traces


class ViewerTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.campus, cls.flags = load_e9()
        cls.agent = NavigationAgent(cls.campus)
        cls.traces = load_traces(cls.campus, E9 / "path_points.csv")

    def payload(self, start, goal, blocked=(), **settings):
        result = self.agent.plan(start, goal, blocked_edges=blocked, **settings)
        return route_payload(self.campus, result, blocked, self.flags)

    def test_model_frame(self):
        self.assertEqual(world((1, 2, 3)), [1, 3, -2])
        self.assertEqual(world(node_position(self.campus.nodes["N01"])), [0, 0, 0])
        data = json.loads(MODEL.with_name("e9_campus_mesh.json").read_bytes())
        for mesh in data["meshes"]:
            if mesh["category"] == "path":
                self.assertEqual([world(p) for p in mesh["centerline"]],
                                 [world(p) for p in self.traces[mesh["id"]]])

    def test_trace_reversal_and_weights(self):
        forward = self.payload("N19", "N21")
        reverse = self.payload("N21", "N19")
        self.assertEqual(forward["route"], [world(p) for p in self.traces["E63"]])
        self.assertEqual(forward["route"][::-1], reverse["route"])
        self.assertEqual(forward["startPoint"], reverse["goalPoint"])
        self.assertEqual(forward["distance"], 57.544)
        for algorithm in ALGORITHMS:
            route = self.payload("N01", "N03", algorithm=algorithm)
            self.assertEqual(route["algorithm"], algorithm)
            self.assertEqual(route["route"][0], route["startPoint"])
            self.assertEqual(route["route"][-1], route["goalPoint"])
            self.assertEqual(route["review"], sorted(self.flags.intersection(route["edges"])))
        self.assertEqual(self.payload("N01", "N03")["distance"], 77.244)
        self.assertTrue(self.payload("N16", "N12")["review"])

    def test_replan_and_clear(self):
        detour = self.payload("N19", "N21", ["E63"])
        self.assertEqual(detour["distance"], 108.679)
        self.assertNotIn("E63", detour["edges"])
        self.assertEqual(detour["blocked"]["E63"], [world(p) for p in self.traces["E63"]])
        closed = self.payload("N19", "N21", ["E48", "E63"])
        self.assertEqual(set(closed["blocked"]), {"E48", "E63"})
        for route in (closed, self.payload("N19", "N21", require_step_free=True)):
            self.assertFalse(route["found"])
            self.assertIsNone(route["distance"])
            self.assertEqual(route["route"], [])
            self.assertEqual(route["edges"], [])
        same = self.payload("N21", "N21")
        self.assertTrue(same["found"])
        self.assertEqual(same["distance"], 0)
        self.assertEqual(same["route"], [])
        self.assertEqual(same["startPoint"], same["goalPoint"])

    def test_local_assets_and_component_contract(self):
        for name in ("index.html", "viewer.min.js", "THREE-LICENSE.txt"):
            self.assertGreater((PUBLIC / name).stat().st_size, 0)
        self.assertIn('src="viewer.min.js"', (PUBLIC / "index.html").read_text(encoding="utf-8"))
        self.assertTrue(MODEL.is_file())
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20)
        with patch("frontend.viewer_3d.declare_component") as declare:
            app.run()
            self.assertFalse(app.exception)
            args = declare.return_value.call_args.kwargs
            self.assertEqual(args["key"], "campus_3d")
            self.assertEqual(args["navigation"]["distance"], 77.244)
            self.assertLess(len(json.dumps(args["navigation"])), 5000)
            app.selectbox(key="start").set_value("N10")
            app.selectbox(key="goal").set_value("N05").run()
            self.assertEqual(declare.return_value.call_args.kwargs["navigation"]["avoidedStairs"], {})
            app.radio(key="policy").set_value("Avoid stairs").run()
            detour = declare.return_value.call_args.kwargs["navigation"]
            stairs = detour["avoidedStairs"]
            self.assertEqual(stairs["E14"]["trace"], [world(p) for p in self.traces["E14"]])
            self.assertEqual(stairs["E14"]["marker"], world(node_position(self.campus.nodes["N28"])))
            self.assertNotIn("E13", stairs)
            self.assertNotIn("E14", detour["edges"])
            calls = declare.return_value.call_count
            app.segmented_control(key="map_mode").set_value("2D graph").run()
            self.assertFalse(app.exception)
            self.assertEqual(declare.return_value.call_count, calls)
            self.assertEqual(app.metric[0].value, "122.809 m")

