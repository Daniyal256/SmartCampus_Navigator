"""Check printable and interactive representations against the actual E-9 network."""
import csv
import json
from pathlib import Path
import struct
from unittest import TestCase

from blender.facility_plan import (
    SITES, SHELLS, SHARED, check_layout, inside, intersect_rect, inventory,
)
from core.coordinates import node_position
from frontend.campus_data import E9, load_e9
from visualization.route_geometry import load_traces


FOLDER = Path(__file__).resolve().parents[1] / "blender"


class CampusFacilities(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.campus, _ = load_e9()
        cls.traces = load_traces(cls.campus, E9 / "path_points.csv")
        with (E9 / "building_dimensions.csv").open(encoding="utf-8-sig", newline="") as source:
            cls.register = {r["building_id"]: r for r in csv.DictReader(source)}
        cls.manifest = json.loads((FOLDER / "visual_geometry.json").read_text(encoding="utf-8"))
        cls.records = cls.manifest["destinations"]
        export = json.loads((FOLDER / "e9_campus_mesh.json").read_text(encoding="utf-8"))
        cls.meshes = {m["id"]: m for m in export["meshes"]}
        cls.labels = {o["node_id"]: o for o in export["labels"]}
        with (FOLDER / "e9_campus.glb").open("rb") as stream:
            size = struct.unpack_from("<I", stream.read(20), 12)[0]
            cls.gltf = json.loads(stream.read(size))

    def test_inventory_and_anchors(self):
        self.assertEqual(self.manifest, inventory(self.campus, self.register))
        sites = {f"N{i:02}" for i in range(1,26)}
        self.assertEqual(set(self.records), sites)
        self.assertEqual(set(self.labels), sites)
        supported = {b["id"]: b for b in self.campus.data["buildings"]}
        self.assertEqual(set(SHARED), {"N03","N04","N05"})
        self.assertEqual({k for k,r in self.records.items() if r["kind"] in SHELLS},
                         {"N08","N12","N13","N14","N18","N24"})
        self.assertEqual({r["building_id"] for r in self.records.values() if r["kind"]=="building"},
                         set(supported))
        for node, item in self.records.items():
            with self.subTest(node=node):
                for field in ("source","evidence","confidence","limitations","name"):
                    self.assertTrue(item[field])
                self.assertEqual(item["facility_id"], "F"+node[1:])
                self.assertEqual(item["navigation_xyz"], list(node_position(self.campus.nodes[node])))
                self.assertEqual(self.labels[node]["anchor"], item["anchor_xyz"])
                self.assertEqual(self.labels[node]["name"], item["name"])
                if node in SHARED:
                    self.assertEqual(item["building_id"], "B02")
                    self.assertIsNone(item["dimensions_m"])
                if item["building_id"] in supported:
                    b = supported[item["building_id"]]
                    self.assertTrue(inside(item["anchor_xyz"], b["footprint_m"]))
                    self.assertEqual(item["anchor_xyz"][2], b["height_m"])

    def test_exported_facility_metadata(self):
        extras = self.gltf["asset"]["extras"]
        self.assertEqual(extras["world_axes"], ["east","up","south"])
        self.assertEqual(extras["metadata_axes"], ["east","north","up"])
        nodes = {n["name"]:n["extras"] for n in self.gltf["nodes"]}
        for key,item in self.records.items():
            group = {"building":"pin","shared_poi":"signage"}.get(item["kind"],"facility")
            for exported in (nodes[key], self.meshes[key]):
                self.assertEqual(exported["representation"], item["kind"])
                self.assertEqual(exported["visibility_group"], group)
                self.assertEqual(exported.get("building_id"), item["building_id"])
                self.assertEqual(exported["visual_anchor_xyz"], item["anchor_xyz"])
                self.assertEqual(exported["navigation_xyz"], item["navigation_xyz"])
                self.assertEqual(exported["facility_id"], item["facility_id"])
                self.assertEqual(exported["display_name"], item["name"])
        for key in SHARED:
            self.assertGreater(min(p[2] for p in self.meshes[key]["vertices"]), 6)

    def test_trace_clearance_and_conflict_detection(self):
        check_layout(self.campus,self.traces)
        # Cross a shop with both endpoints outside. An endpoint-only test misses this.
        with self.assertRaisesRegex(ValueError, "N08 conflicts with test"):
            check_layout(self.campus, {"test":[(-200,43,0),(-183,43,0)]})
        with self.assertRaisesRegex(ValueError, "N01 conflicts with test"):
            check_layout(self.campus, {"test":[(-5,6,0),(5,6,0)]})

    def test_new_sites_free_of_decorative_planting(self):
        for name in ("Tree group", "Garden patches"):
            points = self.meshes[name]["vertices"]
            for node, site in SITES.items():
                margin = 1.4 if site[6] in SHELLS else 0
                self.assertFalse(any(intersect_rect(site,p,p,margin) for p in points), (name,node))

    def test_meshes_fit_checked_envelopes(self):
        for key,site in SITES.items():
            item,mesh = self.records[key],self.meshes[key]
            self.assertEqual(item["dimensions_m"], list(site[2:4]))
            self.assertEqual(item["height_m"], site[5])
            self.assertTrue(mesh["illustrative"])
            shell = item["kind"] in SHELLS
            margin = 1.4 if shell else .0001
            for point in mesh["vertices"]:
                self.assertTrue(intersect_rect(site,point,point,margin), key)
                if key == "N01" and point[2] < 4.59:
                    self.assertTrue(any(intersect_rect((-2,y,2.4,1.7,0),point,point,.0001)
                                        for y in (-5.9,5.9)))
            if shell:
                self.assertLessEqual({"Glass","Roof "+item["facility_id"],"Bronze","Limestone"},
                                     set(mesh["face_materials"]))
                self.assertAlmostEqual(max(v[2] for v in mesh["vertices"]),site[5],places=4)
        self.assertIn("Terracotta",self.meshes["N11"]["face_materials"])
        self.assertIn("Turf",self.meshes["N19"]["face_materials"])
        for node in ("N06","N25"):
            self.assertIn("Asphalt",self.meshes[node]["face_materials"])
