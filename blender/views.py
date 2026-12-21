"""Orthographic presentation views and independently switchable annotations."""
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector


# Eye direction, focus buildings (empty = all), minimum visible span.
VIEWS = {
    "overview": ((.69, -1, 1.08), (), 0),
    "plan": ((0, 0, 1), (), 0),
    "ltc-iaa": ((.32, -1, .43), ("B02", "B10"), 120),
    "central-west": ((.54, -1, .63), ("B15", "B16", "B17", "B21", "B22"), 158),
}


def make_labels(campus, register, material, add, mesh_object):
    def ink(name, color):
        mat = material(name, color)
        shader = mat.node_tree.nodes.new("ShaderNodeEmission")
        shader.inputs["Color"].default_value = (*color, 1)
        mat.node_tree.links.new(shader.outputs[0], mat.node_tree.nodes["Material Output"].inputs[0])
        return mat

    white = ink("Paper", (1.65, 1.65, 1.55))
    dark = ink("Ink", (.009, .029, .05))
    gate = ink("Gate label", (.005, .155, .14))
    structures = {register[b["id"]]["entrance_node"]: b for b in campus.data["buildings"]}
    for node_id, node in campus.nodes.items():
        if node["kind"] != "destination":
            continue
        building = structures.get(node_id)
        if building:
            xs, ys = zip(*building["footprint_m"])
            anchor = (sum(xs)/len(xs), sum(ys)/len(ys), building["height_m"])
            key, name = building["id"], building["name"]
        else:
            anchor = (*node["position_m"], 6 if node_id == "N01" else 3)
            key, name = node_id, node["name"]
        prominent = building or node_id == "N01"
        text = bpy.data.curves.new(key + " name", "FONT")
        text.body = name
        text.align_x = text.align_y = "CENTER"
        text.materials.append(white if prominent else dark)
        obj = add("Labels", "Label " + key, text)
        obj["anchor"] = anchor
        obj["node_id"] = node_id
        obj["target_id"] = key
        plate = mesh_object("Label_Plates", "Plate " + key,
                            [(-1,-1,0), (1,-1,0), (1,1,0), (-1,1,0)], [(0,1,2,3)],
                            gate if node_id == "N01" else dark if building else white)
        for part in (obj, plate):
            part.visible_shadow = False
            part.visible_diffuse = False
            part.visible_glossy = False


def arrange(scene, view):
    eye, focus, minimum = VIEWS[view]
    eye = Vector(eye).normalized()
    rotation = Quaternion() if view == "plan" else eye.to_track_quat("Z", "Y")
    camera = scene.camera
    camera.rotation_euler = rotation.to_euler()
    objects = [scene.objects[key] for key in focus] if focus else [scene.objects["Ground surface"]]
    points = [rotation.inverted() @ (obj.matrix_world @ v.co) for obj in objects for v in obj.data.vertices]
    x, y, _ = zip(*points)
    centre = Vector(((min(x)+max(x))/2, (min(y)+max(y))/2, 0))
    camera.location = rotation @ centre + 650*eye
    span = max(max(x)-min(x), (max(y)-min(y))*1.6, minimum) * (1.09 if not focus else 1.15)
    camera.data.ortho_scale = span
    bpy.context.view_layer.update()
    boxes = []
    labels = bpy.data.collections["Labels"].objects
    for obj in sorted(labels, key=lambda o: o.name):
        key = obj["target_id"]
        plate = scene.objects["Plate " + key]
        x, y, z = rotation.inverted() @ Vector(obj["anchor"]) - centre
        primary = key.startswith("B") or key == "N01"
        unit = span/2240
        size = unit * (31 if primary else 25)
        obj.data.size = size
        bpy.context.view_layer.update()
        width = max(v[0] for v in obj.bound_box) - min(v[0] for v in obj.bound_box)
        w, h = width/2 + .41*size, .58*size
        plate.scale = (w, h, 1)
        # Reject edge-clipped labels, then find the closest non-overlapping row.
        skip = abs(x)+w > .495*span or abs(y)+h > .305*span
        if not primary and view != "plan":
            skip = True
        if focus and key.startswith("B") and key not in focus:
            skip = True
        if not key.startswith("B"):
            y += h + 12*unit
        for step in (0, 1, -1, 2, -2, 3, -3):
            row = y + step*2.4*h
            if abs(row)+h < .305*span and all(abs(x-a) > w+c+4*unit or
                                              abs(row-b) > h+d+4*unit for a,b,c,d in boxes):
                break
        else:
            skip = True
        if not skip:
            boxes.append((x, row, w, h))
        for part in (obj, plate):
            part.hide_render = skip
            part.hide_set(skip and view != "overview")
            part.rotation_euler = rotation.to_euler()
            part.location = rotation @ (centre + Vector((x, row, z+40))) + eye*(.06 if part == obj else 0)
    bpy.context.view_layer.update()


if __name__ == "__main__":
    scene = bpy.context.scene
    folder = Path(__file__).resolve().parents[1] / "docs" / "renders" / "level2"
    folder.mkdir(parents=True, exist_ok=True)
    for name in VIEWS:
        arrange(scene, name)
        scene.render.filepath = str(folder / (name + ".png"))
        bpy.ops.render.render(write_still=True)
