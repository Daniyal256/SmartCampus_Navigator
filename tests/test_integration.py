"""Backend consumer-contract checks, independent of UI/benchmark libraries."""

import copy
import csv
import io
import json
from pathlib import Path
import unittest

from algorithms import ALGORITHMS, search
from core.data_loader import load_campus, load_catalog
from core.integration import plan_route


ROOT = Path(__file__).resolve().parents[1]


class BackendIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.demo = load_campus(ROOT / "data/examples/synthetic_demo.json")
        self.floors = load_campus(ROOT / "data/examples/synthetic_alignment.json")
        self.access = load_campus(ROOT / "data/examples/synthetic_accessibility.json")

    def assert_consistent(self, campus, envelope):
        request, result = envelope["request"], envelope["result"]
        route, row = envelope["route"], envelope["evaluation"]
        self.assertEqual(envelope["schema_version"], 1)
        self.assertEqual(envelope["campus_id"], campus.data["campus_id"])
        self.assertEqual(result["path"], route["node_ids"])
        self.assertEqual(result["distance_m"], row["path_cost_m"])
        self.assertEqual(result["elapsed_s"], row["search_elapsed_s"])
        self.assertEqual(result["nodes_expanded"], row["nodes_expanded"])
        self.assertEqual(result["found"], row["found"])
        self.assertIsNone(row["memory_peak_bytes"])
        self.assertEqual(request["blocked_edges"], json.loads(row["blocked_edges_json"]))
        self.assertEqual(result["path"], json.loads(row["path_node_ids_json"]))
        self.assertEqual([segment["edge_id"] for segment in route["segments"]], result["edge_ids"])
        self.assertFalse(set(result["edge_ids"]) & set(request["blocked_edges"]))
        if result["found"]:
            self.assertEqual(len(route["segments"]), len(route["node_ids"]) - 1)
            self.assertEqual(sum(s["distance_m"] for s in route["segments"]), result["distance_m"])
        for i, segment in enumerate(route["segments"]):
            self.assertEqual([segment["from"], segment["to"]], route["node_ids"][i:i+2])
            self.assertEqual(segment["local_coordinates"], route["local_coordinates"][i:i+2])
            if request["avoid_stairs"] or request["require_step_free"]:
                self.assertFalse(segment["stairs"])
            if request["require_step_free"]:
                self.assertEqual(segment["accessibility"], "verified_step_free")
        json.dumps(envelope, allow_nan=False)

    def test_all_algorithms_and_query_inputs_share_one_consistent_envelope(self):
        for campus in (self.demo, self.floors, self.access):
            for query in campus.data["queries"]:
                for algorithm in ALGORITHMS:
                    with self.subTest(campus=campus.data["campus_id"], query=query["id"], algorithm=algorithm):
                        envelope = plan_route(campus, query["start"], query["goal"], algorithm=algorithm)
                        legacy = search(campus, query["start"], query["goal"], algorithm=algorithm)
                        self.assertEqual(set(envelope["result"]), set(legacy.to_dict()))
                        self.assertEqual(envelope["result"]["path"], list(legacy.path))
                        self.assertEqual(envelope["result"]["distance_m"], legacy.distance_m)
                        self.assert_consistent(campus, envelope)

    def test_generator_closures_preserved_in_result_and_evaluation_context(self):
        envelope = plan_route(self.access, "lab_ground", "lab_upper",
                              blocked_edges=(key for key in ["unknown_lift", "unknown_lift"]))
        self.assertEqual(envelope["request"]["blocked_edges"], ["unknown_lift"])
        self.assertEqual(envelope["result"]["distance_m"], 20)
        self.assert_consistent(self.access, envelope)

    def test_replanning_gives_empty_geometry_then_restores_original_route(self):
        initial = plan_route(self.access, "lab_ground", "lab_upper", require_step_free=True)
        failed = plan_route(self.access, "lab_ground", "lab_upper", require_step_free=True,
                            blocked_edges=["vertical_ramp"])
        self.assertFalse(failed["result"]["found"])
        for key in ("node_ids", "labels", "local_coordinates", "model_coordinates", "segments"):
            self.assertEqual(failed["route"][key], [])
        self.assertIsNone(failed["evaluation"]["path_cost_m"])
        self.assert_consistent(self.access, failed)
        restored = plan_route(self.access, "lab_ground", "lab_upper", require_step_free=True)
        self.assertEqual(restored["route"], initial["route"])

    def test_no_alignment_is_explicit_and_zero_length_route_is_renderable(self):
        envelope = plan_route(self.demo, "gate", "gate", blocked_edges=["gate_junction"])
        self.assertEqual(envelope["route"]["local_coordinates"], [[0, 0, 0]])
        self.assertEqual(envelope["route"]["segments"], [])
        self.assertIsNone(envelope["route"]["model_coordinates"])
        self.assertIsNone(envelope["route"]["model_transform"])
        self.assertFalse(envelope["route"]["model_alignment_applied"])
        self.assert_consistent(self.demo, envelope)
        failed = plan_route(self.demo, "gate", "parking", blocked_edges=["gate_junction"])
        self.assertFalse(failed["result"]["found"])
        self.assertEqual(failed["route"]["local_coordinates"], [])
        self.assertIsNone(failed["route"]["model_coordinates"])
        self.assert_consistent(self.demo, failed)

    def test_elevation_alignment_and_costs_are_in_their_correct_frames(self):
        envelope = plan_route(self.floors, "lab_ground", "lab_upper")
        self.assertEqual(envelope["route"]["local_coordinates"][-1], [45, 10, 3.5])
        self.assertEqual(envelope["route"]["model_coordinates"][-1], [90, 245, 5.5])
        self.assertEqual(envelope["result"]["distance_m"], 28)
        self.assertTrue(envelope["route"]["model_alignment_applied"])
        self.assertEqual(envelope["route"]["local_coordinate_units"], "metres")
        self.assertEqual(envelope["route"]["model_transform"],
                         dict(scale=1, rotation_deg=90, translation=[100, 200, 2]))
        self.assert_consistent(self.floors, envelope)

    def test_nonunit_model_scale_does_not_change_search_metric(self):
        self.floors.data["model_alignment"]["scale"] = 2
        envelope = plan_route(self.floors, "lab_ground", "lab_upper")
        self.assertEqual(envelope["route"]["model_coordinates"][-1], [80, 290, 9])
        self.assertEqual(envelope["result"]["distance_m"], 28)
        self.assertEqual(envelope["evaluation"]["path_cost_m"], 28)

    def test_csv_and_json_routes_match_for_consumers(self):
        bundle = load_campus(ROOT / "data/examples/synthetic_csv")
        for algorithm in ALGORITHMS:
            a = plan_route(self.demo, "gate", "parking", algorithm=algorithm)
            b = plan_route(bundle, "gate", "parking", algorithm=algorithm)
            self.assertEqual(a["route"], b["route"])
            self.assertEqual(a["result"]["distance_m"], b["result"]["distance_m"])
            self.assert_consistent(bundle, b)

    def test_exported_records_are_detached_from_campus_and_future_requests(self):
        before = copy.deepcopy(self.floors.data)
        envelope = plan_route(self.floors, "lab_ground", "lab_upper")
        envelope["route"]["local_coordinates"][0][0] = 999
        envelope["route"]["segments"][0]["local_coordinates"][0][1] = 999
        envelope["request"]["blocked_edges"].append("vertical_stairs")
        envelope["result"]["path"].clear()
        self.assertEqual(self.floors.data, before)
        next_route = plan_route(self.floors, "lab_ground", "lab_upper")
        self.assertEqual(next_route["route"]["local_coordinates"][0], [45, 10, 0])
        self.assertEqual(next_route["result"]["distance_m"], 28)

    def test_member3_record_can_be_written_as_a_plain_csv_row(self):
        envelope = plan_route(self.demo, "gate", "parking")
        row = envelope["evaluation"]
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
        decoded = next(csv.DictReader(io.StringIO(stream.getvalue())))
        self.assertEqual(float(decoded["path_cost_m"]), 160)
        self.assertEqual(json.loads(decoded["path_node_ids_json"]), envelope["route"]["node_ids"])
        self.assertEqual(decoded["memory_peak_bytes"], "")

    def test_bad_requests_fail_without_a_partial_or_stale_payload(self):
        cases = [dict(start="missing", goal="lab_upper"),
                 dict(start="lab_ground", goal="lab_upper", algorithm="missing"),
                 dict(start="lab_ground", goal="lab_upper", blocked_edges=["missing"]),
                 dict(start="lab_ground", goal="lab_upper", blocked_edges="unknown_lift"),
                 dict(start="lab_ground", goal="lab_upper", require_step_free="true")]
        for options in cases:
            with self.subTest(options=options), self.assertRaises(ValueError):
                plan_route(self.access, **options)
        self.assertEqual(plan_route(self.access, "lab_ground", "lab_upper")["result"]["distance_m"], 17)

    def test_empty_campus_templates_raise_for_unknown_endpoints(self):
        for campus in load_catalog(ROOT / "data/campuses.json").values():
            with self.assertRaises(ValueError):
                plan_route(campus, "gate", "parking")


if __name__ == "__main__":
    unittest.main()
