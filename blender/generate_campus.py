"""Build E-9 with Blender 4.5 in background mode. See docs/member4-application.md."""

import csv
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "blender"))

from core.coordinates import node_position
from frontend.campus_data import E9, load_e9
from visualization.route_geometry import load_traces


MODEL = ROOT / "blender" / "e9_campus.blend"
PREVIEW = ROOT / "docs" / "e9-isometric.png"
COLLECTIONS = ("Buildings", "Architectural_Details", "Ground", "Walking_Paths",
               "Landscape", "Destination_Markers", "Junction_Markers", "Labels",
               "Reference_Geometry", "Preview")
PATH_WIDTH = 2.0  # Illustration only. Never used for routing.


def inputs():
    campus, flagged = load_e9()
    traces = load_traces(campus, E9 / "path_points.csv")
    with (E9 / "building_dimensions.csv").open(encoding="utf-8-sig", newline="") as source:
        register = {r["building_id"]: r for r in csv.DictReader(source)}
    buildings = campus.data["buildings"]
    if {r["building_id"] for r in register.values() if r["footprint_xy_m"]} != {
            b["id"] for b in buildings}:
        raise ValueError("Metadata and footprint register disagree")
    for building in buildings:
        record = register[building["id"]]
        if (json.loads(record["footprint_xy_m"]) != building["footprint_m"]
                or float(record["height_m"]) != building["height_m"]):
            raise ValueError(f"Conflicting geometry for {building['id']}")
    return campus, flagged, traces, register


def add(group, key, data):
    obj = bpy.data.objects.new(key, data)
    bpy.data.collections[group].objects.link(obj)
    return obj


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = 0.85
    return mat


def mesh_object(group, key, vertices, faces, mat):
    mesh = bpy.data.meshes.new(key)
    mesh.from_pydata(vertices, [], faces)
    if mesh.validate(verbose=True):
        raise ValueError(f"{key}: invalid input mesh")
    mesh.materials.append(mat)
    mesh.update()
    return add(group, key, mesh)


def prism(group, key, ring, height, wall, roof):
    # Keep source vertex order. Only reverse face winding if the ring is clockwise.
    n = len(ring)
    area2 = sum(x*v - y*u for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1]))
    if n < 3 or not area2 or height <= 0:
        raise ValueError(f"{key}: invalid extrusion")
    order = list(range(n)) if area2 > 0 else list(reversed(range(n)))
    vertices = [(x, y, z) for z in (0, height) for x, y in ring]
    faces = [order[::-1], [i+n for i in order]]
    faces.extend((i, j, j+n, i+n) for i, j in zip(order, order[1:] + order[:1]))
    obj = mesh_object(group, key, vertices, faces, wall)
    mesh = obj.data
    mesh.materials.append(roof)
    mesh.polygons[1].material_index = 1
    if group == "Buildings":
        # Ear clipping respects the re-entrant corners, unlike a triangle fan.
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        bmesh.ops.triangulate(bm, faces=[bm.faces[0], bm.faces[1]], ngon_method="EAR_CLIP")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
    return obj


def poly(group, key, xyz):
    curve = bpy.data.curves.new(key, "CURVE")
    curve.dimensions = "3D"
    spline = curve.splines.new("POLY")
    spline.points.add(len(xyz) - 1)
    for point, coord in zip(spline.points, xyz):
        point.co = (*coord, 1)
    return add(group, key, curve)


def paths(campus, flagged, traces):
    # A separate, shallow display cross-section leaves the centreline at Z=0.
    half = PATH_WIDTH / 2
    profile = poly("Reference_Geometry", "Walkway profile",
                   [(-half, 0, 0), (half, 0, 0), (half, 0.04, 0), (-half, 0.04, 0)])
    profile.data.splines[0].use_cyclic_u = True
    profile.hide_render = True
    profile.hide_set(True)
    normal = material("Candidate walkway", (0.018, 0.29, 0.29))
    review = material("Outline review", (0.79, 0.094, 0.039))
    for edge in campus.data["edges"]:
        key = edge["id"]
        obj = poly("Walking_Paths", key, traces[key])
        obj.data.twist_mode = "Z_UP"
        obj.data.bevel_mode = "OBJECT"
        obj.data.bevel_object = profile
        obj.data.use_fill_caps = True
        obj.data.materials.append(review if key in flagged else normal)
        obj["outline_review"] = key in flagged
        obj["graph_distance_m"] = edge["distance_m"]
        obj["endpoints"] = edge["from"] + " / " + edge["to"]


def markers(campus, register):
    navy = material("Destination", (0.017, 0.066, 0.15))
    junction = material("Junction", (0.025, 0.16, 0.22))
    gate = material("Main Entrance", (1.0, 0.42, 0.022))
    sites = {r["entrance_node"]: r["building_id"] for r in register.values()}
    for key, node in campus.nodes.items():
        destination = node["kind"] == "destination"
        group = "Destination_Markers" if destination else "Junction_Markers"
        sides, radius, height, mat = (20, 1.65, 3, navy) if destination else (4, 1.35, 1, junction)
        if key == "N01":
            sides, radius, height, mat = 24, 2.45, 6, gate
        angles = [math.tau*i/sides for i in range(sides)]
        ring = [(radius*math.cos(t), radius*math.sin(t)) for t in angles]
        obj = prism(group, key, ring, height, mat, mat)
        obj.location = node_position(node)
        obj["location_name"] = node["name"]
        if key in sites:
            obj["site"] = sites[key]
            obj["marker_only"] = not register[sites[key]]["footprint_xy_m"]


def preview_setup(scene, points):
    camera = add("Preview", "E9 Isometric", bpy.data.cameras.new("Isometric"))
    scene.camera = camera
    camera.data.type = "ORTHO"
    direction = Vector((1, -1, 1)).normalized()
    rotation = (-direction).to_track_quat("-Z", "Y")
    camera.rotation_euler = rotation.to_euler()
    # Fit the projected geometry, moving only the camera.
    projected = [rotation.inverted() @ Vector(p) for p in points]
    x, y, _ = zip(*projected)
    centre = Vector(((min(x)+max(x))/2, (min(y)+max(y))/2, 0))
    camera.location = rotation @ centre + 650*direction
    camera.data.clip_end = 1500
    camera.data.ortho_scale = max(max(x)-min(x), (max(y)-min(y))*1.6) * 1.16
    sun = add("Preview", "Daylight", bpy.data.lights.new("Daylight", "SUN"))
    sun.location = (-150, -60, 140)
    sun.rotation_euler = Vector((0.55, 0.35, -1)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 2.4
    sun.data.angle = 0.13
    scene.world = bpy.data.worlds.new("Sky")
    scene.world.color = (0.66, 0.75, 0.88)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = "//../docs/e9-isometric.png"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.color_type = "MATERIAL"
                space.overlay.show_overlays = False
                space.region_3d.view_distance = 280
                space.region_3d.view_location = (-160, -35, 0)
                space.region_3d.view_rotation = rotation
                space.region_3d.view_perspective = "ORTHO"


def build(campus, flagged, traces, register):
    if not bpy.app.background:
        raise RuntimeError("Use a fresh background process to build the scene")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "E-9 | Draft simulation"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene.unit_settings.length_unit = "METERS"
    scene["axes"] = "X east | Y north | Z up | N01 origin"
    scene["notice"] = campus.data["notes"]
    scene["review_edges"] = ", ".join(sorted(flagged))
    scene["credits"] = "© OpenStreetMap contributors, ODbL, https://www.openstreetmap.org/copyright"
    scene["heights"] = "Google Open Buildings 2.5D Temporal V1 (2023), CC BY 4.0, modified Copernicus Sentinel-2"
    scene["illustrative_width_m"] = PATH_WIDTH
    for name in COLLECTIONS:
        scene.collection.children.link(bpy.data.collections.new(name))

    wall = material("Plaster", (0.85, 0.78, 0.64))
    roof = material("Roof", (0.39, 0.54, 0.66))
    ink = material("Building IDs", (0.008, 0.029, 0.053))
    ground = material("Flat reference surface", (0.79, 0.83, 0.82))
    bounds = [p for points in traces.values() for p in points]
    for b in campus.data["buildings"]:
        key, ring, height = b["id"], b["footprint_m"], b["height_m"]
        obj = prism("Buildings", key, ring, height, wall, roof)
        obj["building_name"] = b["name"]
        obj["estimated_height_m"] = height
        obj["outline_source"] = register[key]["source"]
        bounds.extend(tuple(v.co) for v in obj.data.vertices)
    # An illustrative backdrop, not a surveyed land parcel.
    x, y, _ = zip(*bounds)
    pad = max(x) - min(x)  # extend the neutral backdrop beyond the camera frame
    left, right, low, high = min(x)-pad, max(x)+pad, min(y)-pad, max(y)+pad
    corners = [(left, low, 0), (right, low, 0), (right, high, 0), (left, high, 0)]
    mesh_object("Ground", "Ground surface", corners, [(0, 1, 2, 3)], ground)
    paths(campus, flagged, traces)
    markers(campus, register)
    preview_setup(scene, bounds)
    for b in campus.data["buildings"]:
        key = b["id"]
        text = bpy.data.curves.new(key + " ID", "FONT")
        text.body = key
        text.align_x = text.align_y = "CENTER"
        text.size = 6
        text.materials.append(ink)
        obj = add("Labels", "Label " + key, text)
        x, y = zip(*b["footprint_m"])
        obj.location = (sum(x)/len(x), sum(y)/len(y), b["height_m"] + 2)
        obj.rotation_euler = scene.camera.rotation_euler
        obj.visible_shadow = False
    bpy.context.view_layer.update()
    return scene


if __name__ == "__main__":
    from validate_campus import validate

    data = inputs()
    scene = build(*data)
    validate(scene, *data)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(MODEL), compress=True, relative_remap=False)
    if "--preview" in sys.argv:
        scene.render.filepath = str(PREVIEW)
        bpy.ops.render.render(write_still=True)
