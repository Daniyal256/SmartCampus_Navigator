import math
import tempfile
from pathlib import Path
from unittest import TestCase

from algorithms import ALGORITHMS
from core.agent import NavigationAgent
from core.coordinates import node_position
from frontend.campus_data import E9, load_e9
from visualization.route_geometry import load_traces, route_polyline


class GeometryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.campus, cls.flagged = load_e9()
        cls.source = E9 / "path_points.csv"
        cls.traces = load_traces(cls.campus, cls.source)
        cls.agent = NavigationAgent(cls.campus)

    def line(self, result):
        return route_polyline(self.campus, self.traces, result)

    def test_network(self):
        self.assertEqual(len(self.traces), 62)
        self.assertEqual(sum(map(len, self.traces.values())), 222)
        for edge in self.campus.data["edges"]:
            points = self.traces[edge["id"]]
            self.assertEqual(points[0], node_position(self.campus.nodes[edge["from"]]))
            self.assertEqual(points[-1], node_position(self.campus.nodes[edge["to"]]))
            length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
            self.assertLess(abs(length - edge["distance_m"]), 0.001)

    def test_order_and_errors(self):
        header, *rows = self.source.read_text(encoding="utf-8-sig").splitlines()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "points.csv"
            path.write_text("\n".join([header, *reversed(rows)]))
            self.assertEqual(load_traces(self.campus, path), self.traces)
            for bad in (rows[1:], rows + rows[:1], ["E01,0,nan,0", *rows[1:]],
                        ["E01,0,1,0", *rows[1:]], rows + ["E99,0,0,0"],
                        ["E01,0,bad,0", *rows[1:]], [r for r in rows if not r.startswith("E01,")]):
                path.write_text("\n".join([header, *bad]))
                with self.assertRaises(ValueError):
                    load_traces(self.campus, path)

    def test_reverse_and_cost(self):
        result = self.agent.plan("N01", "N03")
        line = self.line(result)
        self.assertEqual(line[0], (0, 0, 0))
        self.assertEqual(line[::-1], self.line(self.agent.plan("N03", "N01")))
        self.assertEqual(len(line), 1 + sum(len(self.traces[k])-1 for k in result.edge_ids))
        self.assertEqual(result.distance_m, 77.244)
        with self.assertRaises(ValueError):
            route_polyline(self.campus, {}, result)

    def test_policies(self):
        for algorithm in ALGORITHMS:
            result = self.agent.plan("N01", "N05", algorithm=algorithm,
                                     blocked_edges=["E05"], avoid_stairs=True)
            self.assertNotIn("E05", result.edge_ids)
            self.assertEqual(self.line(result)[-1], node_position(self.campus.nodes["N05"]))
        self.assertEqual(self.line(self.agent.plan("N01", "N01")), ((0, 0, 0),))
        self.assertEqual(self.line(self.agent.plan("N01", "N03", require_step_free=True)), ())
        self.assertEqual(self.line(self.agent.plan("N01", "N03", blocked_edges=["E01"])), ())
        review = self.agent.plan("N16", "N12")
        self.assertTrue({"E46", "E61"} <= self.flagged.intersection(review.edge_ids))
        self.assertTrue(self.line(review))
