import math
import tempfile
from pathlib import Path
from unittest import TestCase

import networkx as nx

from algorithms import ALGORITHMS
from core.agent import NavigationAgent
from core.coordinates import node_position
from frontend.campus_data import E9, load_e9
from visualization.graph_2d import campus_graph, display_positions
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
        self.assertEqual(len(self.traces), 63)
        self.assertEqual(sum(map(len, self.traces.values())), 228)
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

    def test_e63_trace_and_routing(self):
        graph = campus_graph(self.campus)
        points = self.traces["E63"]
        positions = display_positions(graph)
        self.assertEqual(points[0][:2], positions["N19"])
        self.assertEqual(points[-1][:2], positions["N21"])
        self.assertEqual(graph["N19"]["N21"]["id"], "E63")
        self.assertEqual([p[:2] for p in points[1:-1]],
                         [(-250,-83),(-265,-86),(-267,-99),(-272,-104)])
        estimate = round(sum(math.dist(a,b) for a,b in zip(points,points[1:])), 3)
        self.assertEqual(graph["N19"]["N21"]["weight"], estimate)
        self.assertNotIn("E63", self.flagged)
        original = graph.copy()
        original.remove_edge("N19", "N21")
        self.assertEqual({e["id"] for _,_,e in original.edges(data=True)},
                         {f"E{i:02}" for i in range(1,63)})
        for start,goal,line in (("N19","N21",points),("N21","N19",points[::-1])):
            for algorithm in ALGORITHMS:
                with self.subTest(algorithm=algorithm, start=start):
                    for closed,network in ((False,graph),(True,original),(False,graph)):
                        route = self.agent.plan(start,goal,algorithm=algorithm,
                                                blocked_edges=["E63"] if closed else [])
                        self.assertTrue(route.found)
                        self.assertTrue(nx.is_simple_path(network,route.path))
                        self.assertAlmostEqual(route.distance_m, nx.path_weight(network,route.path,"weight"))
                        self.assertEqual(self.line(route)[0],line[0])
                        self.assertEqual(self.line(route)[-1],line[-1])
                        if closed:
                            self.assertNotIn("E63",route.edge_ids)
                        if algorithm != "dfs" and not closed:
                            self.assertEqual(route.edge_ids,("E63",))
                            self.assertEqual(self.line(route),line)
                        if algorithm in ("ucs","astar","bidirectional"):
                            self.assertAlmostEqual(route.distance_m,
                                nx.shortest_path_length(network,start,goal,weight="weight"))
                    strict = self.agent.plan(start,goal,algorithm=algorithm,require_step_free=True)
                    self.assertFalse(strict.found)
                    self.assertEqual(self.line(strict),())

    def test_e9_heuristic_lower_bound(self):
        graph = campus_graph(self.campus)
        for start, distances in nx.all_pairs_dijkstra_path_length(graph,weight="weight"):
            self.assertEqual(len(distances),len(self.campus.nodes))
            for goal,cost in distances.items():
                lower = math.dist(node_position(self.campus.nodes[start]),
                                  node_position(self.campus.nodes[goal]))
                self.assertLessEqual(lower,cost+1e-9,(start,goal))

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
                                     blocked_edges=["E05"])
            self.assertNotIn("E05", result.edge_ids)
            self.assertEqual(self.line(result)[-1], node_position(self.campus.nodes["N05"]))
            detour = self.agent.plan("N01", "N05", algorithm=algorithm,
                                     blocked_edges=["E05"], avoid_stairs=True)
            self.assertNotIn("E14", detour.edge_ids)
            self.assertEqual(self.line(detour)[-1], node_position(self.campus.nodes["N05"]))
            no_route = self.agent.plan("N01", "N05", algorithm=algorithm,
                                       blocked_edges=["E05", "E12"], avoid_stairs=True)
            self.assertFalse(no_route.found)
            self.assertEqual(self.line(no_route), ())
        self.assertEqual(self.line(self.agent.plan("N01", "N01")), ((0, 0, 0),))
        self.assertEqual(self.line(self.agent.plan("N01", "N03", require_step_free=True)), ())
        self.assertEqual(self.line(self.agent.plan("N01", "N03", blocked_edges=["E01"])), ())
        review = self.agent.plan("N16", "N12")
        self.assertTrue({"E46", "E61"} <= self.flagged.intersection(review.edge_ids))
        self.assertTrue(self.line(review))
