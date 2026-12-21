"""Asset contract checks with ordinary project Python, without Blender."""
from collections import Counter
import json
import math
from pathlib import Path
import struct
from unittest import TestCase

from core.coordinates import node_position
from frontend.campus_data import E9, load_e9
from visualization.route_geometry import load_traces


MODELS = Path(__file__).resolve().parents[1] / "blender"


class CampusExports(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((MODELS / "e9_campus_mesh.json").read_text(encoding="utf-8"))
        cls.meshes = {m["id"]: m for m in cls.data["meshes"]}
        cls.campus, cls.flagged = load_e9()

    def test_layers_and_materials(self):
        self.assertEqual(len(self.meshes), len(self.data["meshes"]))
        self.assertEqual(Counter(m["category"] for m in self.meshes.values()),
                         dict(building=9, facade=9, roof_detail=1, landscape=2, ground=1,
                              path=63, destination=25, junction=24))
        for color in self.data["materials"].values():
            self.assertRegex(color, "^#[0-9a-f]{6}$")
        for key, mesh in self.meshes.items():
            vertices = mesh["vertices"]
            self.assertTrue(all(len(v) == 3 and all(map(math.isfinite, v)) for v in vertices))
            self.assertTrue(mesh["faces"])
            self.assertEqual(len(mesh["faces"]), len(mesh["face_materials"]))
            self.assertLessEqual(set(mesh["face_materials"]), set(self.data["materials"]))
            for face in mesh["faces"]:
                self.assertTrue(len(face) == len(set(face)) == 3 and min(face) >= 0
                                and max(face) < len(vertices), key)
                a, b, c = (vertices[i] for i in face)
                u = [x-y for x,y in zip(b, a)]
                v = [x-y for x,y in zip(c, a)]
                self.assertTrue(any(u[i]*v[i-1] != u[i-1]*v[i] for i in range(3)), key)

    def test_coordinate_and_graph_contract(self):
        self.assertEqual(self.data["coordinates"], dict(axes=["east", "north", "up"],
                         origin_node="N01", units="metres", origin=self.campus.data["origin"]))
        self.assertEqual(self.meshes["N01"]["position"], [0, 0, 0])
        self.assertEqual({label["node_id"] for label in self.data["labels"]},
                         {k for k,n in self.campus.nodes.items() if n["kind"] == "destination"})
        for key, node in self.campus.nodes.items():
            self.assertEqual(tuple(self.meshes[key]["position"]), node_position(node))
        traces = load_traces(self.campus, E9 / "path_points.csv")
        self.assertEqual(sum(len(self.meshes[k]["centerline"]) for k in traces), 228)
        self.assertEqual(set(self.data["review_edges"]), self.flagged)
        for edge in self.campus.data["edges"]:
            key = edge["id"]
            path = self.meshes[key]
            self.assertEqual(path["outline_review"], key in self.flagged)
            self.assertEqual(path["graph_distance_m"], edge["distance_m"])
            self.assertEqual(tuple(map(tuple, path["centerline"])), traces[key])

    def test_facade_groups_and_footprints(self):
        for building in self.campus.data["buildings"]:
            key, height = building["id"], building["height_m"]
            base, details = self.meshes[key], self.meshes["Facade " + key]
            self.assertEqual(base["building_id"], key)
            self.assertEqual(details["building_id"], key)
            self.assertTrue(details["illustrative"])
            self.assertTrue(all(0 <= z <= height for x,y,z in details["vertices"]))
            xyz = base["vertices"]
            self.assertEqual(len(xyz), 2 * len(building["footprint_m"]))
            for x,y in building["footprint_m"]:
                for z in (0, height):
                    self.assertLess(min(math.dist(v, (x,y,z)) for v in xyz), .00004)

    def test_masjid_ornaments_above_preserved_roof(self):
        from blender.facility_plan import inside

        building = next(b for b in self.campus.data["buildings"] if b["id"] == "B22")
        ornaments = self.meshes["B22 roof ornaments"]
        self.assertEqual(ornaments["category"], "roof_detail")
        self.assertEqual(ornaments["building_id"], "B22")
        self.assertTrue(ornaments["illustrative"])
        self.assertEqual(building["height_m"], 19.5)
        heights = [p[2] for p in ornaments["vertices"]]
        self.assertEqual((min(heights), max(heights)), (19.5, 36.5))
        self.assertEqual(ornaments["dome_top_m"], 31.0)
        self.assertEqual(ornaments["minaret_top_m"], max(heights))
        self.assertTrue(all(inside(p, building["footprint_m"]) for p in ornaments["vertices"]))
        self.assertTrue({"Ivory","Brass","Teal tile","Turquoise"} <= set(ornaments["face_materials"]))

    def test_paving_surface_winding_and_c_block_connections(self):
        for edge in self.campus.data["edges"]:
            record = self.meshes[edge["id"]]
            top = 0
            for tri in record["faces"]:
                a,b,c = (record["vertices"][i] for i in tri)
                if min(a[2],b[2],c[2]) > .039:
                    top += 1
                    self.assertGreater((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]),
                                       0, edge["id"])
            self.assertEqual(top, 2*(len(record["centerline"])-1))
        self.assertEqual(self.meshes["E52"]["centerline"][0], self.meshes["N21"]["position"])
        self.assertEqual(self.meshes["E56"]["centerline"][-1], self.meshes["N21"]["position"])
        self.assertEqual(self.meshes["E48"]["centerline"][-1], self.meshes["N19"]["position"])
        shortcut = self.meshes["E63"]
        self.assertEqual(shortcut["centerline"][0], self.meshes["N19"]["position"])
        self.assertEqual(shortcut["centerline"][-1], self.meshes["N21"]["position"])
        self.assertEqual(set(shortcut["face_materials"]), {"Candidate walkway"})
        self.assertEqual(max(p[2] for p in shortcut["vertices"]), .044)
        self.assertFalse(shortcut["outline_review"])

    def test_landscaping_clearance(self):
        traces = load_traces(self.campus, E9 / "path_points.csv")
        paths = [(a, b) for line in traces.values() for a, b in zip(line, line[1:])]
        rings = [b["footprint_m"] for b in self.campus.data["buildings"]]
        for key in ("Tree group", "Garden patches"):
            for x, y, z in self.meshes[key]["vertices"]:
                for ring in rings:
                    crossings = sum((ay > y) != (by > y) and x < ax+(y-ay)*(bx-ax)/(by-ay)
                                    for (ax,ay),(bx,by) in zip(ring, ring[1:]+ring[:1]))
                    self.assertEqual(crossings % 2, 0)
                for (ax,ay,_), (bx,by,_) in paths:
                    dx, dy = bx-ax, by-ay
                    t = max(0, min(1, ((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)))
                    self.assertGreater(math.hypot(x-ax-t*dx, y-ay-t*dy), 1)

    def test_portable_glb(self):
        raw = (MODELS / "e9_campus.glb").read_bytes()
        magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
        self.assertEqual((magic, version, size, kind), (b"glTF", 2, len(raw), b"JSON"))
        gltf = json.loads(raw[20:20+length])
        n, kind = struct.unpack_from("<I4s", raw, 20+length)
        binary = memoryview(raw)[28+length:]
        self.assertEqual((kind, n), (b"BIN\x00", len(binary)))
        self.assertEqual(len(gltf["buffers"]), 1)
        self.assertNotIn("uri", gltf["buffers"][0])
        self.assertEqual(gltf["asset"]["version"], "2.0")

        def unpack(index):
            accessor = gltf["accessors"][index]
            view = gltf["bufferViews"][accessor["bufferView"]]
            fmt = struct.Struct({5126: "<fff", 5123: "<H", 5125: "<I", 5121: "<B"}[
                accessor["componentType"]])
            start = view.get("byteOffset", 0)
            offset = start + accessor.get("byteOffset", 0)
            stride = view.get("byteStride", fmt.size)
            self.assertEqual(view["buffer"], 0)
            self.assertLessEqual(start+view["byteLength"], n)
            self.assertLessEqual(offset+(accessor["count"]-1)*stride+fmt.size, start+view["byteLength"])
            return [fmt.unpack_from(binary, offset+i*stride) for i in range(accessor["count"])]

        self.assertEqual({node["name"] for node in gltf["nodes"]}, set(self.meshes))
        self.assertEqual(len(gltf["scenes"][gltf["scene"]]["nodes"]), len(self.meshes))
        for node in gltf["nodes"]:
            self.assertFalse({"matrix", "translation", "scale", "rotation", "children"} & node.keys())
            source = self.meshes[node["name"]]
            self.assertEqual(node["extras"]["category"], source["category"])
            positions, count = set(), 0
            for primitive in gltf["meshes"][node["mesh"]]["primitives"]:
                self.assertEqual(primitive.get("mode", 4), 4)
                vertices = unpack(primitive["attributes"]["POSITION"])
                indices = unpack(primitive["indices"])
                self.assertEqual(len(indices) % 3, 0)
                self.assertTrue(all(i < len(vertices) for i, in indices))
                if source["category"] == "path":
                    # glTF uses Y up. Check the actual indexed triangles after export.
                    for i in range(0, len(indices), 3):
                        a,b,c = (vertices[j] for j, in indices[i:i+3])
                        if min(a[1],b[1],c[1]) > .039:
                            self.assertGreater((b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2]),
                                               0, node["name"])
                count += len(indices)//3
                # Undo Blender's Z-up to glTF Y-up mapping.
                positions.update((round(x,6), round(-z,6), round(y,6)) for x,y,z in vertices)
            self.assertEqual(count, len(source["faces"]))
            self.assertEqual(positions, set(map(tuple, source["vertices"])), node["name"])

    def test_rebuild_sources_are_local(self):
        folder = MODELS / "materials"
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        for asset in manifest.values():
            self.assertTrue(asset["author"])
            self.assertEqual(asset["license"], "CC0-1.0")
            for url in asset["files"].values():
                self.assertTrue(url.startswith("https://dl.polyhaven.org/"))
                self.assertGreater((folder / url.split("/")[-1]).stat().st_size, 0)

    def test_embedded_pbr_and_uvs(self):
        raw = (MODELS / "e9_campus.glb").read_bytes()
        size = struct.unpack_from("<I", raw, 12)[0]
        doc = json.loads(raw[20:20+size])
        binary = memoryview(raw)[28+size:]
        for image in doc["images"]:
            self.assertNotIn("uri", image)
            view = doc["bufferViews"][image["bufferView"]]
            start = view.get("byteOffset", 0)
            end = start + view["byteLength"]
            self.assertLessEqual(end, len(binary))
            header = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8"}
            self.assertTrue(bytes(binary[start:start+8]).startswith(header[image["mimeType"]]))
        for texture in doc["textures"]:
            self.assertIn(texture["source"], range(len(doc["images"])))
        materials = {m["name"]: m for m in doc["materials"]}
        for key in ("Brick", "Clay brick", "Ivory", "Campus", "Lawn", "Roof B02",
                    "Roof B22", "Light stone", "Candidate walkway"):
            material = materials[key]
            pbr = material["pbrMetallicRoughness"]
            for channel in (pbr["baseColorTexture"], pbr["metallicRoughnessTexture"],
                            material["normalTexture"]):
                self.assertIn(channel["index"], range(len(doc["textures"])))
        for key in ("Olive", "Leaf", "Hedge", "Pine", "Blossom"):
            self.assertEqual(materials[key]["alphaMode"], "MASK")
            self.assertTrue(materials[key]["doubleSided"])
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                attrs = prim["attributes"]
                uv = doc["accessors"][attrs["TEXCOORD_0"]]
                self.assertEqual(uv["count"], doc["accessors"][attrs["POSITION"]]["count"])
                self.assertEqual((uv["componentType"], uv["type"]), (5126, "VEC2"))
                view = doc["bufferViews"][uv["bufferView"]]
                start = view.get("byteOffset", 0) + uv.get("byteOffset", 0)
                for i in range(uv["count"]):
                    point = struct.unpack_from("<ff", binary, start+i*view.get("byteStride", 8))
                    self.assertTrue(all(map(math.isfinite, point)))
