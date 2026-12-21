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
from site_details import facade, landscape
from facilities import build_facilities
from masjid import roof_features
from facility_plan import SITES, SHARED, check_layout, inventory, rect
from views import arrange, make_labels
import surfaces


MODEL = ROOT / "blender" / "e9_campus.blend"
COLLECTIONS = ("Buildings", "Architectural_Details", "Ground", "Walking_Paths", "Facilities",
               "Landscape", "Destination_Markers", "Junction_Markers", "Labels", "Roof_Details",
               "Reference_Geometry", "Preview", "Review_Flags", "Label_Plates")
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
    def profile(name, top):
        section = poly("Reference_Geometry", name,
                       [(-half, 0, 0), (-half, top, 0), (half, top, 0), (half, 0, 0)])
        section.data.splines[0].use_cyclic_u = True
        section.hide_render = True
        section.hide_set(True)
        return section

    standard = profile("Walkway profile", .04)
    # Prevent coplanar faces at the shallow E56/E63 junction in Cycles and glTF.
    shortcut = profile("E63 display profile", .044)
    normal = material("Candidate walkway", (0.88, 0.88, 0.83))
    review = material("Outline review", (0.79, 0.094, 0.039))
    for edge in campus.data["edges"]:
        key = edge["id"]
        obj = poly("Walking_Paths", key, traces[key])
        obj.data.twist_mode = "Z_UP"
        obj.data.bevel_mode = "OBJECT"
        obj.data.bevel_object = shortcut if key == "E63" else standard
        obj.data.use_fill_caps = True
        obj.data.materials.append(normal)
        obj["outline_review"] = key in flagged
        obj["graph_distance_m"] = edge["distance_m"]
        obj["endpoints"] = edge["from"] + " / " + edge["to"]
        if key in flagged:
            overlay = poly("Review_Flags", "Review " + key, traces[key])
            overlay.data.bevel_depth = .28
            overlay.data.bevel_resolution = 0
            overlay.data.materials.append(review)
            overlay["edge_id"] = key
    bpy.data.collections["Review_Flags"].hide_render = True
    bpy.data.collections["Review_Flags"].hide_viewport = True


def markers(campus, register):
    navy = material("Destination", (0.017, 0.066, 0.15))
    junction = material("Junction", (0.025, 0.16, 0.22))
    sites = {r["entrance_node"]: r["building_id"] for r in register.values()}
    for key, node in campus.nodes.items():
        destination = node["kind"] == "destination"
        group = "Destination_Markers" if destination else "Junction_Markers"
        sides, radius, height, mat = (16, .82, .085, navy) if destination else (4, .64, .06, junction)
        angles = [math.tau*i/sides for i in range(sides)]
        ring = [(radius*math.cos(t), radius*math.sin(t)) for t in angles]
        obj = prism(group, key, ring, height, mat, mat)
        obj.location = node_position(node)
        if key in SITES or key in SHARED:
            obj.hide_render = True
            obj.hide_set(True)
        obj["location_name"] = node["name"]
        if key in sites:
            obj["site"] = sites[key]
            obj["marker_only"] = not register[sites[key]]["footprint_xy_m"]


def preview_setup(scene):
    camera = add("Preview", "E9 Isometric", bpy.data.cameras.new("Isometric"))
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.clip_end = 1500
    sun = add("Preview", "Daylight", bpy.data.lights.new("Daylight", "SUN"))
    sun.location = (-150, -60, 140)
    sun.rotation_euler = Vector((0.55, 0.35, -1)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 3.55
    sun.data.color = (1,.944,.85)
    sun.data.angle = .145
    scene.world = bpy.data.worlds.new("Sky")
    scene.world.color = (0.44, 0.52, 0.63)
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 18
    scene.cycles.transparent_max_bounces = 48
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 2240, 1400
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = "//../docs/renders/final-refinement/plan-corrected.png"
    bpy.context.view_layer.update()
    arrange(scene, "plan")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.color_type = "MATERIAL"
                space.overlay.show_overlays = False
                space.region_3d.view_distance = 280
                space.region_3d.view_location = (-160, -35, 0)
                space.region_3d.view_rotation = camera.rotation_euler.to_quaternion()
                space.region_3d.view_perspective = "CAMERA"


def build(campus, flagged, traces, register):
    if not bpy.app.background:
        raise RuntimeError("Use a fresh background process to build the scene")
    check_layout(campus,traces)
    records = inventory(campus,register)["destinations"]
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

    material("Plaster", (.88,.81,.68))
    material("Light stone", (.72,.58,.43))
    roof = material("Roof", (.29,.33,.37))
    ground = material("Flat reference surface", (.65,.67,.64))
    for name, color in {
        "Limestone": (.91,.86,.77), "Brick": (.48,.135,.07),
        "Sandstone": (.62,.39,.19), "Slate": (.045,.075,.10),
        "Glass": (.041,.103,.16), "Sky glass": (.118,.237,.31),
        "Marine glass": (.039,.155,.221), "Clay brick": (.48,.17,.083),
        "Ivory": (.91,.824,.68), "Walnut": (.17,.059,.022),
        "Turquoise": (.028,.244,.222), "Patina": (.072,.38,.32),
        "Teal tile": (.009,.105,.112), "Brass": (.67,.395,.113),
        "Bronze": (.36,.20,.089), "Asphalt": (.17,.18,.19),
        "Blossom": (.54,.22,.18), "Hedge": (.09,.21,.058),
        "Lawn": (.22,.395,.13), "Sage": (.31,.46,.19),
        "Leaf": (.15,.35,.10), "Olive": (.29,.42,.1),
        "Pine": (.047,.215,.115), "Bark": (.19,.095,.05),
        "Terracotta": (.51,.17,.08), "Turf": (.044,.27,.153), "Field": (.07,.36,.185),
    }.items():
        material(name, color)
    bounds = [p for points in traces.values() for p in points]
    bounds.extend((*p,0) for site in SITES.values() for p in rect(site))
    cladding = {"B07":"Light stone","B09":"Sandstone","B10":"Ivory","B16":"Light stone",
                "B17":"Ivory","B21":"Light stone","B22":"Ivory"}
    for b in campus.data["buildings"]:
        key, ring, height = b["id"], b["footprint_m"], b["height_m"]
        obj = prism("Buildings", key, ring, height, bpy.data.materials[cladding.get(key,"Plaster")], roof)
        facade(b, campus.nodes[register[key]["entrance_node"]]["position_m"])
        if key == "B22":
            roof_features(b)
        obj["building_name"] = b["name"]
        obj["estimated_height_m"] = height
        obj["outline_source"] = register[key]["source"]
        bounds.extend(tuple(v.co) for v in obj.data.vertices)
    # An illustrative backdrop, not a surveyed land parcel.
    x, y, _ = zip(*bounds)
    pad = max(x) - min(x)  # extend the neutral backdrop beyond the camera frame
    left, right, low, high = min(x)-pad, max(x)+pad, min(y)-pad, max(y)+pad
    corners = [(left, low, 0), (right, low, 0), (right, high, 0), (left, high, 0)]
    mesh_object("Preview", "Backdrop", [(x,y,-.25) for x,y,_ in corners], [(0, 1, 2, 3)], ground)
    from mathutils.geometry import convex_hull_2d
    rim = [Vector((x+13*math.cos(t), y+13*math.sin(t))) for x,y,_ in bounds
           for t in (i*math.tau/16 for i in range(16))]
    island = list(dict.fromkeys(tuple(rim[i]) for i in convex_hull_2d(rim)))
    base = prism("Ground", "Ground surface", island, .25, ground, material("Campus", (.32,.425,.255)))
    base.location.z = -.25
    additions = build_facilities(campus,records)
    # The seeded planting algorithm depends on the number and order of segments.
    # Reproduce the approved planting, then check it against the new strip at validation.
    landscape(campus.data["buildings"], {k:v for k,v in traces.items() if k != "E63"})
    paths(campus, flagged, traces)
    markers(campus, register)
    make_labels(records, material, add, mesh_object)
    preview_setup(scene)
    surfaces.apply(scene, campus.data["buildings"] + additions, traces)
    bpy.context.view_layer.update()
    return scene


if __name__ == "__main__":
    from validate_campus import validate

    data = inputs()
    scene = build(*data)
    validate(scene, *data)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(MODEL), compress=True, relative_remap=False)
    MODEL.with_name("visual_geometry.json").write_text(
        json.dumps(inventory(data[0],data[3]), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
