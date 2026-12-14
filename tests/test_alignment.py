import copy
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from algorithms import search
from core.alignment import ModelAlignment
from core.data_loader import load_campus, validate
from core.errors import DatasetError
from core.graph import Campus
from core.validation import audit_campus


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/examples/synthetic_alignment.json"


class CoordinateAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.campus = load_campus(FIXTURE)

    def codes(self, report):
        return {issue.code for issue in report.issues}

    def test_transform_round_trip_and_axis_orientation(self):
        transform = ModelAlignment(scale=2, rotation_deg=90, translation=(100, 200, 3))
        actual = transform.to_model((4, 5, 6))
        for a, b in zip(actual, (90, 208, 15)):
            self.assertAlmostEqual(a, b)
        for a, b in zip(transform.to_local(actual), (4, 5, 6)):
            self.assertAlmostEqual(a, b)
        self.assertEqual(ModelAlignment().to_model((1, 2, 3)), (1, 2, 3))

    def test_invalid_alignment_metadata_rejected_by_loader(self):
        cases = [None, [], {"scale": 0}, {"scale": -1}, {"scale": True},
                 {"rotation_deg": math.nan}, {"translation": None}, {"translation": [1, 2]},
                 {"translation": [0, 0, math.inf]}, {"typo": 1}, {"anchors": {}},
                 {"anchors": [{"node_id": "gate", "model_position": [0, 0]}]},
                 {"anchors": [{"node_id": "gate", "model_position": [0,0,0]}]*2}]
        for metadata in cases:
            with self.subTest(metadata=metadata):
                data = copy.deepcopy(self.campus.data)
                data["model_alignment"] = metadata
                with self.assertRaises(DatasetError):
                    validate(data)

    def test_synthetic_alignment_passes_without_claiming_real_readiness(self):
        before = copy.deepcopy(self.campus.data)
        report = audit_campus(self.campus)
        self.assertTrue(report.passes_checks)
        self.assertEqual(self.codes(report), {"unverified_dataset"})
        self.assertEqual(report.statistics["geographic_points_checked"], 9)
        self.assertLess(report.statistics["max_geographic_residual_m"], 1e-6)
        self.assertEqual(report.statistics["model_anchors_checked"], 3)
        self.assertEqual(report.statistics["max_model_residual"], 0)
        self.assertTrue(report.readiness_issues)
        json.dumps(report.to_dict(), allow_nan=False)
        self.assertEqual(self.campus.data, before)

    def test_alignment_does_not_change_route_cost_and_stairs_filter_works(self):
        for algorithm in ("ucs", "astar", "bidirectional"):
            normal = search(self.campus, "lab_ground", "lab_upper", algorithm=algorithm)
            avoiding = search(self.campus, "lab_ground", "lab_upper", algorithm=algorithm, avoid_stairs=True)
            self.assertEqual(normal.distance_m, 28)
            self.assertEqual(avoiding.distance_m, 30)
            self.assertIn("vertical_stairs", normal.edge_ids)
            self.assertIn("vertical_ramp", avoiding.edge_ids)
        transform = ModelAlignment.from_metadata(self.campus.data["model_alignment"])
        for row in self.campus.nodes.values():
            transform.to_model((*row["position_m"], row["elevation_m"]))
        self.assertEqual(search(self.campus, "lab_ground", "lab_upper").distance_m, 28)

    def test_model_anchor_mismatch_and_tolerance(self):
        self.campus.data["model_alignment"]["anchors"][0]["model_position"][0] += 0.5
        report = audit_campus(self.campus)
        self.assertFalse(report.passes_checks)
        self.assertIn("model_alignment_mismatch", self.codes(report))
        self.assertTrue(audit_campus(self.campus, alignment_tolerance=0.6).passes_checks)

    def test_bad_origin_or_shifted_local_frame_is_detected(self):
        for row in self.campus.data["nodes"]:
            row["position_m"][0] += 100  # All edges stay the same length.
        report = audit_campus(self.campus)
        self.assertIn("coordinate_mismatch", self.codes(report))
        self.assertFalse(report.passes_checks)

    def test_missing_origin_and_invalid_reference(self):
        self.campus.data.pop("origin")
        report = audit_campus(self.campus)
        self.assertIn("missing_origin", self.codes(report))
        self.assertTrue(report.passes_checks)
        self.campus.data["nodes"][0]["latitude"] = 91
        self.assertIn("invalid_geographic_reference", self.codes(audit_campus(self.campus)))

    def test_missing_and_unknown_model_anchors(self):
        metadata = self.campus.data["model_alignment"]
        metadata["anchors"] = metadata["anchors"][:1]
        report = audit_campus(self.campus)
        self.assertIn("alignment_anchor_coverage", self.codes(report))
        self.assertIn("alignment_vertical_unchecked", self.codes(report))
        metadata["anchors"][0]["node_id"] = "missing"
        self.assertFalse(audit_campus(self.campus).passes_checks)
        self.assertIn("unknown_alignment_node", self.codes(audit_campus(self.campus)))

    def test_undeclared_floor_transition_and_missing_elevations(self):
        edge = next(e for e in self.campus.data["edges"] if e["id"] == "vertical_ramp")
        edge["connection_type"] = "walkway"
        self.assertIn("missing_vertical_connection", self.codes(audit_campus(self.campus)))
        for row in self.campus.data["nodes"]:
            if row["floor"] == 1:
                row.pop("elevation_m")
        report = audit_campus(self.campus)
        self.assertIn("floor_elevation_conflict", self.codes(report))
        self.assertIn("missing_elevation", self.codes(report))

    def test_disconnected_graph_isolated_node_and_unreachable_queries(self):
        self.campus.data["edges"] = [e for e in self.campus.data["edges"] if e["id"] != "gate_junction"]
        report = audit_campus(self.campus)
        self.assertFalse(report.passes_checks)
        self.assertEqual(report.statistics["components"], 2)
        self.assertIn("disconnected_graph", self.codes(report))
        self.assertIn("unreachable_query", self.codes(report))

    def test_invalid_mutated_graph_returns_diagnostics(self):
        self.campus.data["edges"][0]["distance_m"] = 1
        report = audit_campus(self.campus)
        self.assertFalse(report.passes_checks)
        self.assertEqual(self.codes(report), {"invalid_dataset"})

    def test_old_json_and_csv_still_audit_without_alignment(self):
        for dataset in ("data/examples/synthetic_demo.json", "data/examples/synthetic_csv"):
            campus = load_campus(ROOT / dataset)
            report = audit_campus(campus)
            self.assertTrue(report.passes_checks)
            self.assertIn("model_alignment_unchecked", self.codes(report))

    def test_zero_and_invalid_tolerances(self):
        self.assertTrue(audit_campus(self.campus, alignment_tolerance=0).passes_checks)
        for value in (-1, math.nan, math.inf, True):
            with self.assertRaises(ValueError):
                audit_campus(self.campus, coordinate_tolerance_m=value)

    def test_cli_audit_exit_codes_and_json(self):
        def run(*args):
            return subprocess.run([sys.executable, "-m", "cli", "--dataset", str(FIXTURE), *args],
                                  cwd=ROOT, capture_output=True, text=True)
        result = run("--audit")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)[0]["passes_checks"])
        self.assertEqual(run("--audit", "--require-ready").returncode, 1)
        self.assertEqual(run("--audit", "--alignment-tolerance", "-1").returncode, 2)
        self.assertEqual(run("--audit", "--start", "gate", "--goal", "lab_upper").returncode, 2)
        self.assertEqual(run("--alignment-tolerance", "0.5").returncode, 2)
        with tempfile.TemporaryDirectory() as folder:
            self.campus.data["model_alignment"]["rotation_deg"] = 0
            path = Path(folder) / "wrong-alignment.json"
            path.write_text(json.dumps(self.campus.data))
            failed = subprocess.run([sys.executable, "-m", "cli", "--dataset", str(path), "--audit"],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(failed.returncode, 1, failed.stderr)
            self.assertFalse(json.loads(failed.stdout)[0]["passes_checks"])

    def test_csv_keeps_alignment_and_explicit_floor_connection_types(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            data = self.campus.data
            metadata = {key: value for key, value in data.items() if key not in ("nodes", "edges", "queries")}
            metadata["default_source_ids"] = ["synthetic_alignment"]
            (directory / "metadata.json").write_text(json.dumps(metadata))

            def write(name, fields, rows):
                with (directory / name).open("w", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(rows)

            write("locations.csv", ["node_id", "name", "x", "y", "z", "floor", "latitude", "longitude", "building_id"], [
                dict(node_id=n["id"], name=n["name"], x=n["position_m"][0], y=n["position_m"][1],
                     z=n["elevation_m"], floor=n["floor"], latitude=n["latitude"], longitude=n["longitude"],
                     building_id=n.get("building_id", "")) for n in data["nodes"]])
            rows = [dict(edge_id=e["id"], source=e["from"], destination=e["to"], distance_m=e["distance_m"],
                         stairs=str(e["stairs"]).lower(), connection_type=e["connection_type"]) for e in data["edges"]]
            fields = ["edge_id", "source", "destination", "distance_m", "stairs", "connection_type"]
            write("connections.csv", fields, rows)
            write("test_queries.csv", ["start", "goal"], [dict(start="gate", goal="lab_upper")])
            loaded = load_campus(directory)
            self.assertTrue(audit_campus(loaded).passes_checks)
            self.assertEqual(search(loaded, "lab_ground", "lab_upper", avoid_stairs=True).distance_m, 30)
            rows[0]["connection_type"] = "stairs"
            write("connections.csv", fields, rows)
            with self.assertRaisesRegex(DatasetError, "connections.csv:2: connection_type"):
                load_campus(directory)
