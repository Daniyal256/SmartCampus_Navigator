from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from frontend.campus_data import load_e9, locations
from frontend.map_view import campus_figure
from core.agent import NavigationAgent
from matplotlib.colors import to_hex
from matplotlib.collections import LineCollection
from visualization.graph_2d import BLOCKED, COLORS


APP = Path(__file__).resolve().parents[1] / "app.py"


class PlannerTests(TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=20).run()
        self.assertFalse(self.app.exception)

    def test_campus(self):
        campus, flagged = load_e9()
        self.assertEqual(campus.data["campus_id"], "e9")
        self.assertEqual((len(locations(campus)), len(locations(campus, True))), (25, 49))
        self.assertEqual(len(flagged), 13)
        self.assertIn("Simulation", self.app.markdown[0].value)

    def test_dataset_error(self):
        with patch("frontend.campus_data.load_e9", side_effect=ValueError("invalid CSV")):
            self.app.run()
        self.assertIn("invalid CSV", self.app.error[0].value)
        self.assertFalse(self.app.metric)

    def test_algorithms_and_same_location(self):
        app = self.app
        self.assertEqual(app.selectbox(key="algorithm").value, "astar")
        self.assertEqual(app.metric[0].value, "77.244 m")
        for algorithm in ("ucs", "bidirectional", "bfs", "dfs"):
            app.selectbox(key="algorithm").set_value(algorithm).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.metric), 4)
            if algorithm in ("ucs", "bidirectional"):
                self.assertEqual(app.metric[0].value, "77.244 m")
        app.selectbox(key="goal").set_value("N01").run()
        self.assertEqual(app.metric[0].value, "0.000 m")
        self.assertEqual(app.metric[3].value, "0")

    def test_junctions(self):
        app = self.app
        app.toggle(key="junctions").set_value(True).run()
        app.selectbox(key="start").set_value("N26").run()
        self.assertEqual(app.selectbox(key="start").value, "N26")
        app.toggle(key="junctions").set_value(False).run()
        self.assertEqual(app.selectbox(key="start").value, "N01")
        self.assertEqual(app.metric[0].value, "77.244 m")

    def test_replanning(self):
        app = self.app
        app.selectbox(key="goal").set_value("N05").run()
        original = app.metric[0].value
        app.multiselect(key="blocked").set_value(["E05"]).run()
        self.assertEqual(app.metric[0].value, "146.230 m")
        app.multiselect(key="blocked").set_value(["E05", "E01"]).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.metric)
        self.assertIn("No route", app.warning[0].value)
        self.assertFalse(any("via E" in item.value for item in app.markdown))
        app.multiselect(key="blocked").set_value(["E05"]).run()
        self.assertEqual(app.metric[0].value, "146.230 m")
        app.button[0].click().run()
        self.assertEqual(app.metric[0].value, original)
        self.assertEqual(app.multiselect[0].value, [])

    def test_e63_replans_on_closure_and_reopening(self):
        app = self.app
        campus,_ = load_e9()
        agent = NavigationAgent(campus)
        app.selectbox(key="start").set_value("N19")
        app.selectbox(key="goal").set_value("N21").run()
        for closed in ([], ["E63"], []):
            app.multiselect(key="blocked").set_value(closed).run()
            self.assertFalse(app.exception)
            route = agent.plan("N19","N21",blocked_edges=closed)
            self.assertEqual(app.metric[0].value,f"{route.distance_m:.3f} m")
            self.assertEqual(app.metric[3].value,str(route.hops))
            self.assertEqual(any("via E63" in m.value for m in app.markdown),not closed)
        app.radio(key="policy").set_value("Strict step-free").run()
        self.assertFalse(app.metric)
        self.assertIn("No verified step-free", app.warning[0].value)

    def test_policies(self):
        app = self.app
        app.radio(key="policy").set_value("Avoid stairs").run()
        self.assertEqual(app.metric[0].value, "77.244 m")
        app.radio(key="policy").set_value("Strict step-free").run()
        self.assertIn("No verified step-free", app.warning[0].value)
        self.assertFalse(app.metric)
        app.selectbox(key="goal").set_value("N01").run()
        self.assertEqual(app.metric[3].value, "0")

    def test_avoid_stairs_replans_reported_stairways(self):
        app = self.app
        cases = (
            ("N10", "N05", "E14", "99.586 m", "122.809 m"),
            ("N24", "N18", "E29", "26.372 m", "105.467 m"),
        )
        for start, goal, edge, standard, detour in cases:
            with self.subTest(edge=edge):
                app.selectbox(key="start").set_value(start)
                app.selectbox(key="goal").set_value(goal)
                app.radio(key="policy").set_value("Standard").run()
                self.assertEqual(app.metric[0].value, standard)
                self.assertTrue(any(f"via {edge}" in row.value for row in app.markdown))

                app.radio(key="policy").set_value("Avoid stairs").run()
                self.assertFalse(app.exception)
                self.assertEqual(app.metric[0].value, detour)
                self.assertFalse(any(f"via {edge}" in row.value for row in app.markdown))

    def test_failed_request(self):
        with patch("frontend.planner.NavigationAgent.plan", side_effect=ValueError("bad edge")):
            self.app.run()
        self.assertIn("bad edge", self.app.error[0].value)
        self.assertFalse(self.app.metric)


class MapTests(TestCase):
    def test_highlights_follow_current_request(self):
        campus, _ = load_e9()
        for blocked in ([], ["E05"], ["E05", "E01"], []):
            result = NavigationAgent(campus).plan("N01", "N05", blocked_edges=blocked)
            ax = campus_figure(campus, result, blocked).axes[0]
            layers = {to_hex(layer.get_colors()[0]): layer.get_segments()
                      for layer in ax.collections if isinstance(layer, LineCollection)}
            self.assertEqual(len(layers.get(BLOCKED, [])), len(blocked))
            self.assertEqual(len(layers.get(COLORS["astar"], [])), len(result.edge_ids))
            self.assertEqual(result.found, "E01" not in blocked)
            self.assertFalse(set(blocked).intersection(result.edge_ids))
