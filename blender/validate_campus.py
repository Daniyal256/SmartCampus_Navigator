"""Blender background checks. Run on the saved file to compare a fresh rebuild."""

import hashlib
import math
from pathlib import Path
import sys

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_campus import COLLECTIONS, build, inputs
from facility_plan import check_layout, inventory, inside
from core.alignment import ModelAlignment
from core.coordinates import node_position


HEIGHTS = {"B02": 12, "B07": 20, "B09": 8, "B10": 23.5, "B15": 11,
           "B16": 12, "B17": 7.5, "B21": 21.5, "B22": 19.5}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def matches(actual, expected):
    # Single-precision Blender coordinates at the E-9 extent.
    return math.dist(actual, expected) < 0.00004


def check_building(obj, building):
    key = obj.name
    mesh = obj.data
    ring = building["footprint_m"]
    height = building["height_m"]
    expected = [(x, y, z) for z in (0, height) for x, y in ring]
    check(height == HEIGHTS[key] and len(mesh.vertices) == len(expected), key + " dimensions")
    for v, xyz in zip(mesh.vertices, expected):
        check(matches(obj.matrix_world @ v.co, xyz), key + " footprint or height")
    area = abs(sum(x*v - y*u for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1]))) / 2
    roof = [face for face in mesh.polygons if face.material_index == 1]
    check(len(roof) == len(ring)-2 and all(f.normal.z > 0.999 for f in roof), key + " roof")
    check(math.isclose(sum(f.area for f in roof), area, rel_tol=1e-5), key + " roof area")
    bm = bmesh.new()
    bm.from_mesh(mesh)
    try:
        check(all(e.is_manifold and e.is_contiguous for e in bm.edges), key + " open/reversed edges")
        check(all(f.calc_area() > 1e-7 for f in bm.faces), key + " degenerate face")
        check(math.isclose(bm.calc_volume(signed=True), area*height, rel_tol=1e-5), key + " volume")
    finally:
        bm.free()


def check_shortcut(scene, surface):
    """Separate the actual E63 paving triangles from every projected obstacle face."""
    surface.calc_loop_triangles()
    strips = [[surface.vertices[i].co.xy for i in tri.vertices]
              for tri in surface.loop_triangles if tri.normal.z > .999]

    def separate(a, b):
        # A separating edge normal also handles vertical obstacle faces projected to lines.
        for triangle in (a, b):
            for i, p in enumerate(triangle):
                axis = (p-triangle[i-1]).orthogonal()
                u = [axis.dot(v) for v in a]
                v = [axis.dot(v) for v in b]
                if max(u) < min(v) or max(v) < min(u):
                    return True
        return False

    xs, ys = zip(*(p for tri in strips for p in tri))
    left, right, bottom, top = min(xs), max(xs), min(ys), max(ys)
    for group in ("Buildings", "Architectural_Details", "Facilities", "Landscape", "Roof_Details"):
        for obj in scene.collection.children[group].objects:
            xy = [(obj.matrix_world @ v.co).xy for v in obj.data.vertices]
            obj.data.calc_loop_triangles()
            for face in obj.data.loop_triangles:
                tri = [xy[i] for i in face.vertices]
                x,y = zip(*tri)
                if max(x)<left or min(x)>right or max(y)<bottom or min(y)>top:
                    continue
                check(all(separate(t,tri) for t in strips), "E63 overlaps " + obj.name)


def validate(scene, campus, flagged, traces, register):
    collections = scene.collection.children
    check(set(collections.keys()) == set(COLLECTIONS), "Scene collections")
    check(scene.unit_settings.system == "METRIC" and scene.unit_settings.scale_length == 1, "Units")
    check(scene.camera.data.type == "ORTHO", "Preview camera")
    check(set(collections["Buildings"].objects.keys()) == set(HEIGHTS), "Unexpected building set")
    check(len(collections["Labels"].objects) == 25, "Label count")
    check_layout(campus,traces)
    records = inventory(campus, register)["destinations"]
    facilities = collections["Facilities"].objects
    check(set(facilities.keys()) == {r["facility_id"] for r in records.values()
                                     if r["kind"] != "building"}, "Facility coverage")
    for label in collections["Labels"].objects:
        item = records[label["node_id"]]
        check(matches(label["anchor"], item["anchor_xyz"]), label.name + " anchor")
        if item["kind"] != "building":
            obj = facilities[item["facility_id"]]
            check(obj["node_id"] == label["node_id"] and obj["representation"] == item["kind"],
                  obj.name + " association")
            if item["height_m"]:
                check(matches((0,0,max(v.co.z for v in obj.data.vertices)),
                              (0,0,item["height_m"])), obj.name + " height")
    check({o["building_id"] for o in collections["Architectural_Details"].objects} == set(HEIGHTS),
          "Facade ownership")
    check({o["edge_id"] for o in collections["Review_Flags"].objects} == flagged, "Review overlay")
    for building in campus.data["buildings"]:
        check_building(scene.objects[building["id"]], building)
        if building["id"] == "B22":
            detail = records["N22"]["roof_detail"]
            crown = collections["Roof_Details"].objects[detail["id"]]
            xyz = [crown.matrix_world @ v.co for v in crown.data.vertices]
            check(crown["illustrative"] and crown["building_id"]=="B22", "Masjid ownership")
            check(all(inside(p,building["footprint_m"]) for p in xyz), "Roof overhang")
            check(min(p.z for p in xyz)==HEIGHTS["B22"] and max(p.z for p in xyz)==detail["top_m"],
                  "Illustrative roof height")

    # Identity is a design constraint, not independent field calibration.
    frame = ModelAlignment()
    check(len(campus.nodes) == 49 and tuple(scene.objects["N01"].location) == (0, 0, 0), "Origin")
    for key, node in campus.nodes.items():
        group = "Destination_Markers" if node["kind"] == "destination" else "Junction_Markers"
        marker = collections[group].objects[key]
        check(matches(marker.matrix_world.translation, frame.to_model(node_position(node))), key)
    for row in register.values():
        if not row["footprint_xy_m"]:
            check(scene.objects[row["entrance_node"]]["marker_only"], row["building_id"])
    paths = collections["Walking_Paths"].objects
    check(len(paths) == len(traces) == 63, "Path count")
    check(len(flagged) == 13 and {o.name for o in paths if o["outline_review"]} == flagged,
          "Outline review flags")
    graph = bpy.context.evaluated_depsgraph_get()
    total = 0
    for edge in campus.data["edges"]:
        key = edge["id"]
        obj = paths[key]
        points = obj.data.splines[0].points
        check(len(points) == len(traces[key]), key + " point count")
        for vertex, xyz in zip(points, traces[key]):
            check(matches(obj.matrix_world @ vertex.co.xyz, xyz), key + " trace")
        total += len(points)
        check(obj["graph_distance_m"] == edge["distance_m"], key + " graph weight")
        evaluated = obj.evaluated_get(graph)
        surface = evaluated.to_mesh()
        try:
            check(len(surface.polygons) and all(math.isfinite(c) for v in surface.vertices for c in v.co),
                  key + " invalid walking surface")
            expected_top = .044 if key == "E63" else .04
            check(math.isclose(max(v.co.z for v in surface.vertices), expected_top, abs_tol=1e-5),
                  key + " profile orientation")
            tops = [p for p in surface.polygons if p.center.z > .039]
            check(len(tops)==len(points)-1 and all(p.normal.z>.999 for p in tops),
                  key + " paving must face upward")
            if key == "E63":
                check_shortcut(scene, surface)
        finally:
            evaluated.to_mesh_clear()
    check(total == 228, "Point count")
    for obj in scene.objects:
        if obj.type == "MESH":
            check(all(math.isfinite(c) for v in obj.data.vertices for c in v.co), obj.name)
            obj.data.calc_loop_triangles()
            check(all(t.area > 0 for t in obj.data.loop_triangles), obj.name + " degenerate triangles")
            check(not obj.data.validate(verbose=True), obj.name + " mesh needed repair")
    print(f"Validated {len(HEIGHTS)} buildings, {len(paths)} paths, {total} samples, "
          f"{len(campus.nodes)} markers and {len(flagged)} review flags.")


def snapshot(scene):
    """Compare semantic geometry, not binary save metadata."""
    records = {}
    for image in bpy.data.images:
        check(image.packed_file and min(image.size) > 0, "Missing packed image " + image.name)
        records["image/" + image.name] = hashlib.sha256(image.packed_file.data).hexdigest()
    for obj in scene.objects:
        data = obj.data
        shape = ()
        if obj.type == "MESH":
            shape = (tuple(tuple(v.co) for v in data.vertices),
                     tuple(tuple(item.uv) for item in data.uv_layers.active.data),
                     tuple((tuple(p.vertices), p.material_index) for p in data.polygons))
        elif obj.type == "CURVE":
            shape = tuple(tuple(p.co) for s in data.splines for p in s.points)
        elif obj.type == "FONT":
            shape = (data.body, data.size)
        elif obj.type == "CAMERA":
            shape = data.ortho_scale
        elif obj.type == "LIGHT":
            shape = data.energy
        records[obj.name] = (obj.users_collection[0].name, obj.type, tuple(obj.location),
                             tuple(obj.rotation_euler), tuple(obj.scale), shape,
                             tuple((slot.name, tuple(slot.material.diffuse_color))
                                   for slot in obj.material_slots),
                             {k: tuple(v) if k == "anchor" else v for k,v in obj.items()})
    return records


if __name__ == "__main__":
    check(bpy.app.background and bpy.data.filepath, "Open the saved model in background mode")
    data = inputs()
    validate(bpy.context.scene, *data)
    saved = snapshot(bpy.context.scene)
    fresh = build(*data)
    validate(fresh, *data)
    rebuilt = snapshot(fresh)
    differences = sorted(k for k in saved.keys() | rebuilt.keys() if saved.get(k) != rebuilt.get(k))
    check(not differences, f"Rebuild differs: {differences}")
    print(f"Reopened file matches rebuild: {len(fresh.objects)} objects, "
          f"{len(bpy.data.images)} packed images, including UVs and image hashes.")
