"""Export the saved campus without modifying the editable file. Run in background."""
import json
import math
import struct
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_campus import MODEL, inputs
from facility_plan import inventory
import surfaces
from core.coordinates import node_position
from validate_campus import validate


LAYERS = {
    "Roof_Details": "roof_detail",
    "Buildings": "building", "Architectural_Details": "facade", "Ground": "ground",
    "Landscape": "landscape", "Walking_Paths": "path",
    "Destination_Markers": "destination", "Junction_Markers": "junction",
}


def color_hex(material):
    def srgb(c):
        return 12.92*c if c <= .0031308 else 1.055*c**(1/2.4)-.055
    return "#" + "".join(f"{round(srgb(c)*255):02x}" for c in material.diffuse_color[:3])


def geometry(obj, category, palette):
    mesh = obj.data
    mesh.calc_loop_triangles()
    vertices, indices, faces, colors = [], {}, [], []
    for tri in mesh.loop_triangles:
        face = []
        for index in tri.vertices:
            point = tuple(round(c, 6) for c in mesh.vertices[index].co)
            if point not in indices:
                indices[point] = len(vertices)
                vertices.append(point)
            face.append(indices[point])
        if len(set(face)) != 3 or not math.isfinite(tri.area) or tri.area <= 0:
            raise ValueError(f"{obj.name}: invalid triangle")
        faces.append(face)
        mat = mesh.materials[tri.material_index]
        if mat.name not in palette:
            palette[mat.name] = color_hex(mat)
        colors.append(mat.name)
    if not faces:
        raise ValueError(f"{obj.name}: no triangles")
    return dict(id=obj.name, vertices=vertices, faces=faces,
                face_materials=colors, **dict(obj.items()))


def cutout_leaves(path):
    """Set glTF binary leaf alpha to depth-tested MASK, avoiding Three.js blend sorting."""
    raw = path.read_bytes()
    length = struct.unpack_from("<I",raw,12)[0]
    doc = json.loads(raw[20:20+length])
    doc["asset"]["extras"] = dict(origin="N01", units="metres", world_axes=["east","up","south"],
                                 metadata_axes=["east","north","up"], status="unverified simulation",
                                 credits=bpy.context.scene["credits"], heights=bpy.context.scene["heights"])
    binary = raw[20+length:]
    for mat in doc["materials"]:
        if mat["name"] in surfaces.FOLIAGE:
            mat.update(alphaMode="MASK",alphaCutoff=.48,doubleSided=True)
    chunk = json.dumps(doc,separators=(",",":")).encode()
    chunk += b" "*(-len(chunk)%4)
    path.write_bytes(struct.pack("<4sIII4s",b"glTF",2,20+len(chunk)+len(binary),
                                 len(chunk),b"JSON")+chunk+binary)


def export():
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Open the generated model in Blender background mode")
    scene = bpy.context.scene
    campus, flagged, traces, register = inputs()
    validate(scene, campus, flagged, traces, register)
    manifest = inventory(campus,register)
    if json.loads(MODEL.with_name("visual_geometry.json").read_text(encoding="utf-8")) != manifest:
        raise ValueError("Rebuild the campus and visual manifest together before exporting")
    records = manifest["destinations"]
    meshes, palette = [], {}
    data = dict(schema_version=1, campus_id="e9", status=campus.data["status"],
                coordinates=dict(units="metres", axes=["east","north","up"],
                                 origin_node="N01", origin=campus.data["origin"]),
                provenance=dict(sources=campus.data["sources"], credits=scene["credits"],
                                notice=scene["notice"], heights=scene["heights"],
                                illustrative="Facilities, facades, landscaping, ground, markers and 2 m paving"),
                visual_manifest="visual_geometry.json",
                review_edges=sorted(flagged), materials=palette, meshes=meshes,
                labels=[dict(id=o["target_id"], node_id=o["node_id"], name=o.data.body,
                             anchor=list(o["anchor"]), navigation_xyz=records[o["node_id"]]["navigation_xyz"])
                        for o in bpy.data.collections["Labels"].objects])
    bpy.ops.object.select_all(action="DESELECT")
    # Bake the evaluated curves and object transforms in this disposable process.
    graph = bpy.context.evaluated_depsgraph_get()
    paving = bpy.data.materials["Candidate walkway"].node_tree
    for node in list(paving.nodes):
        if node.type=="VECT_MATH":
            paving.nodes.remove(node)
    for group, category in LAYERS.items():
        for obj in sorted(list(bpy.data.collections[group].objects), key=lambda o: o.name):
            # Export one object per destination. Use its visible facility in place
            # of the hidden pin, retaining the independent routing position below.
            item = records.get(obj.name)
            obj["visibility_group"] = category
            if item:
                obj["facility_id"] = item["facility_id"]
                obj["representation"] = item["kind"]
                obj["display_name"] = item["name"]
                if item["building_id"]:
                    obj["building_id"] = item["building_id"]
                if item["kind"] != "building":
                    physical = scene.objects[item["facility_id"]]
                    obj.data = physical.data.copy()
                    obj.matrix_world = physical.matrix_world.copy()
                    obj.hide_set(False)
                    obj.hide_render = False
                    obj["illustrative"] = True
                    if "marker_only" in obj:
                        del obj["marker_only"]
                    obj["visibility_group"] = "signage" if item["kind"]=="shared_poi" else "facility"
                else:
                    obj["visibility_group"] = "pin"
            if obj.type == "CURVE":
                converted = bpy.data.meshes.new_from_object(obj.evaluated_get(graph))
                surfaces.project(converted)
                name, props = obj.name, dict(obj.items())
                bpy.data.objects.remove(obj, do_unlink=True)
                obj = bpy.data.objects.new(name, converted)
                bpy.data.collections[group].objects.link(obj)
                for key, value in props.items():
                    obj[key] = value
            elif obj.matrix_world != Matrix.Identity(4):
                obj.data.transform(obj.matrix_world)
                obj.matrix_world = Matrix.Identity(4)
            obj["category"] = category
            if category == "building":
                obj["building_id"] = obj.name
            if category in ("destination", "junction"):
                obj["node_id"] = obj.name
            record = geometry(obj, category, palette)
            if category in ("destination", "junction"):
                record["position"] = node_position(campus.nodes[obj.name])
                obj["navigation_xyz"] = record["navigation_xyz"] = list(record["position"])
            if item:
                obj["visual_anchor_xyz"] = record["visual_anchor_xyz"] = list(map(float,item["anchor_xyz"]))
            if category == "path":
                record["centerline"] = traces[obj.name]
            meshes.append(record)
            obj.select_set(True)
    bpy.context.view_layer.update()
    MODEL.with_name("e9_campus_mesh.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    result = bpy.ops.export_scene.gltf(filepath=str(MODEL.with_suffix(".glb")), export_format="GLB",
                                       export_image_format="AUTO", export_materials="EXPORT",
                                       use_selection=True, export_yup=True, export_extras=True,
                                       export_animations=False, export_cameras=False, export_lights=False)
    if "FINISHED" not in result:
        raise RuntimeError("GLB export failed")
    cutout_leaves(MODEL.with_suffix(".glb"))
    print("Exported", len(meshes), "meshes,", sum(len(m["vertices"]) for m in meshes),
          "vertices,", sum(len(m["faces"]) for m in meshes), "triangles")


if __name__ == "__main__":
    export()
