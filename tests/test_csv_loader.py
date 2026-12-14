import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from algorithms import ALGORITHMS, search
from core.csv_loader import load_test_queries_csv
from core.data_loader import load_campus, load_catalog, load_csv_campus
from core.errors import DatasetError


ROOT = Path(__file__).resolve().parents[1]


class CsvLoaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "campus"
        shutil.copytree(ROOT / "data/examples/synthetic_csv", self.directory)

    def load(self):
        return load_csv_campus(self.directory)

    def rows(self, filename):
        with (self.directory / filename).open(encoding="utf-8-sig", newline="") as h:
            reader = csv.DictReader(h)
            return list(reader.fieldnames), list(reader)

    def write_rows(self, filename, fields, rows, encoding="utf-8"):
        with (self.directory / filename).open("w", encoding=encoding, newline="") as h:
            writer = csv.DictWriter(h, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def change(self, filename, field, value, index=0):
        fields, rows = self.rows(filename)
        if field not in fields:
            fields.append(field)
        rows[index][field] = value
        self.write_rows(filename, fields, rows)

    def metadata(self, **changes):
        path = self.directory / "metadata.json"
        data = json.loads(path.read_text())
        data.update(changes)
        path.write_text(json.dumps(data))

    def test_csv_and_json_have_equivalent_search_results(self):
        campus = self.load()
        original = load_campus(ROOT / "data/examples/synthetic_demo.json")
        self.assertEqual(campus.data["queries"], original.data["queries"])
        self.assertEqual(campus.adjacency(), original.adjacency())
        self.assertTrue(campus.readiness_issues())
        for algorithm in ALGORITHMS:
            for blocked, avoid_stairs in [((), False), (("library_parking",), False),
                                           (("gate_junction",), False), ((), True)]:
                with self.subTest(algorithm=algorithm, blocked=blocked, stairs=avoid_stairs):
                    args = dict(algorithm=algorithm, blocked_edges=blocked, avoid_stairs=avoid_stairs)
                    actual = search(campus, "gate", "parking", **args)
                    expected = search(original, "gate", "parking", **args)
                    self.assertEqual((actual.found, actual.path, actual.edge_ids, actual.distance_m),
                                     (expected.found, expected.path, expected.edge_ids, expected.distance_m))

    def test_directory_dispatch_catalog_and_cli(self):
        self.assertEqual(load_campus(self.directory).adjacency(), self.load().adjacency())
        catalog = self.directory.parent / "catalog.json"
        catalog.write_text(json.dumps({"schema_version": 1, "campuses": [{"id": "synthetic_csv", "file": "campus"}]}))
        self.assertEqual(load_catalog(catalog)["synthetic_csv"].adjacency(), self.load().adjacency())
        result = subprocess.run([sys.executable, "-m", "cli", "--dataset", str(self.directory),
                                  "--start", "gate", "--goal", "parking", "--algorithm", "bidirectional"],
                                 cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)[0]["distance_m"], 160)

    def test_bom_whitespace_quoted_names_and_blank_lines(self):
        fields, rows = self.rows("locations.csv")
        rows[0]["name"] = 'Gate, "north"\npublic entrance'
        rows[0]["node_id"] = " gate "
        self.write_rows("locations.csv", fields, rows, encoding="utf-8-sig")
        with (self.directory / "locations.csv").open("a") as h:
            h.write("\n")
        campus = self.load()
        self.assertEqual(campus.nodes["gate"]["name"], 'Gate, "north"\npublic entrance')

    def test_deterministic_ids_do_not_depend_on_row_order_or_edge_direction(self):
        fields, rows = self.rows("connections.csv")
        fields.remove("edge_id")
        for row in rows:
            del row["edge_id"]
        self.write_rows("connections.csv", fields, rows)
        first = {edge["id"] for edge in self.load().data["edges"]}
        for row in rows:
            row["source"], row["destination"] = row["destination"], row["source"]
        self.write_rows("connections.csv", fields, list(reversed(rows)))
        self.assertEqual(first, {edge["id"] for edge in self.load().data["edges"]})
        self.assertEqual(len(first), 7)

    def test_query_destination_alias_and_generated_id(self):
        self.write_rows("test_queries.csv", ["start", "destination", "notes"],
                        [{"start": "gate", "destination": "parking", "notes": "long route"}])
        queries = load_test_queries_csv(self.directory / "test_queries.csv", self.load().nodes)
        self.assertEqual(queries[0]["goal"], "parking")
        self.assertEqual(queries[0]["notes"], "long route")
        self.assertTrue(queries[0]["id"].startswith("query:"))

    def test_geographic_input_projects_from_documented_origin(self):
        self.metadata(csv_coordinates="geographic", origin={"latitude": 33.7, "longitude": 73.0})
        self.write_rows("locations.csv", ["node_id", "name", "latitude", "longitude", "z", "floor"], [
            dict(node_id="gate", name="Gate", latitude=33.7, longitude=73.0, z=0, floor=0),
            dict(node_id="parking", name="Parking", latitude=33.701, longitude=73.001, z=3.5, floor=1)])
        self.write_rows("connections.csv", ["source", "destination", "distance_m", "stairs"], [
            dict(source="gate", destination="parking", distance_m=160, stairs="YES")])
        campus = self.load()
        self.assertEqual(campus.nodes["gate"]["position_m"], [0, 0])
        x, y = campus.nodes["parking"]["position_m"]
        self.assertTrue(90 < x < 95 and 110 < y < 112)
        self.assertEqual(campus.nodes["parking"]["elevation_m"], 3.5)
        self.assertFalse(search(campus, "gate", "parking", avoid_stairs=True).found)

    def test_row_provenance_overrides_defaults(self):
        self.metadata(default_source_ids=[])
        for filename in ("locations.csv", "connections.csv"):
            fields, rows = self.rows(filename)
            fields.append("source_ids")
            for row in rows:
                row["source_ids"] = "synthetic_design"
            self.write_rows(filename, fields, rows)
        self.assertEqual(self.load().nodes["gate"]["source_ids"], ["synthetic_design"])

    def test_headers_missing_duplicate_unknown_and_wrong_row_width(self):
        path = self.directory / "locations.csv"
        for text in ["", "node_id,node_id\ngate,Gate\n", "node_id,name\ngate,Gate\n",
                     "node_id,name,x,y,typo\ngate,Gate,0,0,x\n",
                     "node_id,name,x,y\ngate,Gate,0\n", "node_id,name,x,y\ngate,Gate,0,0,extra\n",
                     'node_id,name,x,y\ngate,"unterminated,0,0\n']:
            with self.subTest(text=text):
                path.write_text(text)
                with self.assertRaisesRegex(DatasetError, "locations.csv"):
                    self.load()

    def test_invalid_location_values_report_field_and_line(self):
        cases = [("node_id", "", "node_id"), ("name", "", "name"),
                 ("x", "nan", "x"), ("y", "inf", "y"), ("x", "north", "x"),
                 ("z", "-inf", "z"), ("floor", "1.5", "floor")]
        fields, original = self.rows("locations.csv")
        for field, value, expected in cases:
            with self.subTest(field=field, value=value):
                self.write_rows("locations.csv", fields, original)
                self.change("locations.csv", field, value)
                with self.assertRaisesRegex(DatasetError, f"locations.csv:2: {expected}"):
                    self.load()

    def test_duplicate_nodes_and_missing_floor_elevation(self):
        self.change("locations.csv", "node_id", "gate", index=1)
        with self.assertRaisesRegex(DatasetError, "duplicate"):
            self.load()
        fields, rows = self.rows("locations.csv")
        rows[1]["node_id"] = "junction"
        rows[0].update(floor="1", z="")
        self.write_rows("locations.csv", fields, rows)
        with self.assertRaisesRegex(DatasetError, "explicit elevation"):
            self.load()

    def test_connection_errors(self):
        fields, original = self.rows("connections.csv")
        cases = [("source", "missing"), ("destination", "gate"), ("distance_m", "0"),
                 ("distance_m", "-1"), ("distance_m", "NaN"), ("distance_m", "1"),
                 ("stairs", "maybe"), ("stairs", ""), ("accessibility", "yes"),
                 ("source_ids", "missing_source")]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.write_rows("connections.csv", fields, original)
                self.change("connections.csv", field, value)
                with self.assertRaisesRegex(DatasetError, "connections.csv:2:"):
                    self.load()

    def test_duplicate_undirected_connections_and_edge_ids(self):
        fields, rows = self.rows("connections.csv")
        rows.append(dict(rows[0], edge_id="reverse", source="junction", destination="gate"))
        self.write_rows("connections.csv", fields, rows)
        with self.assertRaisesRegex(DatasetError, "duplicate"):
            self.load()
        rows.pop()
        rows[1]["edge_id"] = rows[0]["edge_id"]
        self.write_rows("connections.csv", fields, rows)
        with self.assertRaisesRegex(DatasetError, "edge_id: duplicate"):
            self.load()

    def test_stairs_accessibility_conflict_and_boolean_spellings(self):
        self.change("connections.csv", "stairs", "TRUE")
        self.change("connections.csv", "accessibility", "verified_step_free")
        with self.assertRaisesRegex(DatasetError, "stairs cannot"):
            self.load()
        self.change("connections.csv", "accessibility", "unknown")
        for value, expected in [("TRUE", True), ("1", True), ("yes", True),
                                ("false", False), ("0", False), ("NO", False)]:
            self.change("connections.csv", "stairs", value)
            self.assertIs(self.load().data["edges"][0]["stairs"], expected)

    def test_invalid_queries(self):
        for fields, rows in [(["start"], [{"start": "gate"}]),
                            (["start", "goal", "destination"], [{"start": "gate", "goal": "parking", "destination": "parking"}]),
                            (["start", "goal"], [{"start": "missing", "goal": "parking"}]),
                            (["start", "goal"], [{"start": "gate", "goal": ""}]),
                            (["start", "goal"], [{"start": "gate", "goal": "parking"}]*2)]:
            with self.subTest(fields=fields, rows=rows):
                self.write_rows("test_queries.csv", fields, rows)
                with self.assertRaisesRegex(DatasetError, "test_queries.csv"):
                    self.load()

    def test_metadata_and_missing_file_errors(self):
        path = self.directory / "metadata.json"
        original = path.read_text()
        for changes in [{"csv_coordinates": "pixels"}, {"csv_coordinates": "geographic"},
                        {"origin": {"latitude": 91, "longitude": 73}},
                        {"origin": {"latitude": 33.7}}, {"default_source_ids": ["unknown"]},
                        {"default_source_ids": "synthetic_design"}, {"nodes": []}]:
            with self.subTest(changes=changes):
                path.write_text(original)
                self.metadata(**changes)
                with self.assertRaisesRegex(DatasetError, "metadata.json"):
                    self.load()
        for text in ("{", "[]"):
            path.write_text(text)
            with self.assertRaises(DatasetError):
                self.load()
        path.write_text(original)
        for filename in ("locations.csv", "connections.csv", "test_queries.csv", "metadata.json"):
            file = self.directory / filename
            saved = file.read_bytes()
            file.unlink()
            with self.assertRaisesRegex(DatasetError, filename.replace(".", r"\.")):
                self.load()
            file.write_bytes(saved)

    def test_geographic_row_errors_are_actionable(self):
        self.metadata(csv_coordinates="geographic", origin={"latitude": 33.7, "longitude": 73})
        for lat, lon, x in [("", "", ""), ("33.7", "", ""), ("91", "73", ""),
                            ("33.7", "181", ""), ("33.7", "73", "2")]:
            self.write_rows("locations.csv", ["node_id", "name", "latitude", "longitude", "x"],
                            [dict(node_id="gate", name="Gate", latitude=lat, longitude=lon, x=x)])
            with self.assertRaisesRegex(DatasetError, "locations.csv:2:"):
                self.load()

    def test_elevation_participates_in_distance_validation(self):
        self.change("locations.csv", "z", "12", index=1)
        self.change("locations.csv", "floor", "3", index=1)
        with self.assertRaisesRegex(DatasetError, "3D straight-line"):
            self.load()

    def test_minimal_columns_normalize_defaults_and_preserve_string_ids(self):
        self.write_rows("locations.csv", ["node_id", "name", "x", "y"], [
            dict(node_id="001", name="Gate", x=0, y=0),
            dict(node_id="002", name="Lab", x=3, y=4)])
        self.write_rows("connections.csv", ["source", "destination", "distance_m", "stairs"], [
            dict(source="001", destination="002", distance_m=5, stairs="0")])
        self.write_rows("test_queries.csv", ["start", "goal"], [dict(start="001", goal="002")])
        campus = self.load()
        self.assertIn("001", campus.nodes)
        self.assertEqual(campus.nodes["001"]["kind"], "location")
        self.assertEqual(campus.nodes["001"]["elevation_m"], 0)
        self.assertEqual(campus.data["edges"][0]["accessibility"], "unknown")
        self.assertEqual(search(campus, "001", "002").distance_m, 5)

    def test_unknown_and_duplicate_sources_fail(self):
        for refs in ("unknown", "synthetic_design;synthetic_design", "synthetic_design;"):
            self.change("locations.csv", "source_ids", refs)
            with self.assertRaisesRegex(DatasetError, "source_ids"):
                self.load()

    def test_latitude_columns_and_values_must_be_paired_in_local_mode(self):
        self.change("locations.csv", "latitude", "33.7")
        with self.assertRaisesRegex(DatasetError, "columns must be supplied together"):
            self.load()
        self.change("locations.csv", "longitude", "")
        with self.assertRaisesRegex(DatasetError, "supply both values"):
            self.load()
        self.change("locations.csv", "longitude", "73.0")
        campus = self.load()
        self.assertEqual(campus.nodes["gate"]["position_m"], [0, 0])
        self.assertEqual(campus.nodes["gate"]["latitude"], 33.7)

    def test_header_only_template_is_valid_but_not_submission_ready(self):
        for filename in ("locations.csv", "connections.csv", "test_queries.csv"):
            fields, _ = self.rows(filename)
            self.write_rows(filename, fields, [])
        self.metadata(status="template")
        campus = self.load()
        self.assertEqual(campus.nodes, {})
        self.assertTrue(campus.readiness_issues())


if __name__ == "__main__":
    unittest.main()
