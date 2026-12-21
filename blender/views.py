"""Orthographic presentation views and independently switchable annotations."""
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector


# Eye direction, focus buildings (empty = all), minimum visible span.
VIEWS = {
    "overview": ((.69, -1, 1.08), (), 0),
    "plan": ((0, 0, 1), (), 0),
    "masjid": ((.085,-1,.39), ("B22","B22 roof ornaments"), 59),
    "c-block": ((.36,-1,1.58), ("B21","F19","E48","E52","E55","E56"), 88),
}


def make_labels(records, material, add, mesh_object):
    def ink(name, color):
        mat = material(name, color)
        shader = mat.node_tree.nodes.new("ShaderNodeEmission")
        shader.inputs["Color"].default_value = (*color, 1)
        mat.node_tree.links.new(shader.outputs[0], mat.node_tree.nodes["Material Output"].inputs[0])
        return mat

    white = ink("Paper", (1.65, 1.65, 1.55))
    dark = ink("Ink", (.009, .029, .05))
    gate = ink("Facility label", (.005, .155, .14))
    for node_id, item in records.items():
        building = item["kind"] == "building"
        anchor, name = item["anchor_xyz"], item["name"]
        key = item["building_id"] if building else node_id
        text = bpy.data.curves.new(key + " name", "FONT")
        text.body = name
        text.align_x = text.align_y = "CENTER"
        text.materials.append(white)
        obj = add("Labels", "Label " + key, text)
        obj["anchor"] = anchor
        obj["node_id"] = node_id
        obj["target_id"] = key
        plate = mesh_object("Label_Plates", "Plate " + key,
                            [(-1,-1,0), (1,-1,0), (1,1,0), (-1,1,0)], [(0,1,2,3)],
                            dark if building else gate)
        leader = mesh_object("Label_Plates", "Leader " + key,
                             [(-1,-1,0), (1,-1,0), (1,1,0), (-1,1,0)], [(0,1,2,3)], dark)
        for part in (obj, plate, leader):
            part.visible_shadow = False
            part.visible_diffuse = False
            part.visible_glossy = False


def arrange(scene, view):
    # Architectural cutaway for the detail plate only. Keep C Block shadows.
    for name in ("B21","Facade B21"):
        scene.objects[name].visible_camera = view != "masjid"
    eye, focus, minimum = VIEWS[view]
    eye = Vector(eye).normalized()
    rotation = Quaternion() if view == "plan" else eye.to_track_quat("Z", "Y")
    camera = scene.camera
    camera.rotation_euler = rotation.to_euler()
    objects = [scene.objects[key] for key in focus] if focus else [scene.objects["Ground surface"]]
    points = [rotation.inverted() @ (obj.matrix_world @ v.co.xyz) for obj in objects
              for v in (obj.data.splines[0].points if obj.type=="CURVE" else obj.data.vertices)]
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
        size = unit * (29 if primary else 24)
        obj.data.size = size
        bpy.context.view_layer.update()
        width = max(v[0] for v in obj.bound_box) - min(v[0] for v in obj.bound_box)
        w, h = width/2 + .41*size, .58*size
        plate.scale = (w, h, 1)
        # Reject edge-clipped labels, then find the closest non-overlapping row.
        skip = abs(x)+w > .495*span or abs(y)+h > .305*span
        if view == "masjid" or (not primary and view == "overview"):
            skip = True
        if view == "c-block" and key not in ("N19","B21"):
            skip = True
        if focus and key.startswith("B") and key not in focus:
            skip = True
        # Give small sites breathing room. A stem always ends at the true projected anchor.
        offset = 0 if key.startswith("B") or key in ("N03","N04","N05") else 38
        if key in ("N06","N19","N20","N23","N25"):
            offset = 72 if view == "plan" else 93
        if key == "N01":
            offset = 64
        if key == "B22":
            offset = 87 if view=="overview" else 69
        if view=="c-block" and key=="N19":
            offset = 193
        if key in ("N19","N20","N25","N03","N24","N11","N18"):
            offset *= -1
        for step in (0, 1, -1, 2, -2, 3, -3):
            row = y + offset*unit + step*2.4*h
            if abs(row)+h < .305*span and all(abs(x-a) > w+c+4*unit or
                                              abs(row-b) > h+d+4*unit for a,b,c,d in boxes):
                break
        else:
            skip = True
        if not skip:
            boxes.append((x, row, w, h))
        leader = scene.objects["Leader " + key]
        leader.hide_render = skip or abs(row-y) < h
        leader.hide_set(leader.hide_render)
        leader.rotation_euler = rotation.to_euler()
        leader.scale = (1.25*unit, max(unit,abs(row-y)/2), 1)
        leader.location = rotation @ (centre + Vector((x,(y+row)/2,z+23.9)))
        for part in (obj, plate):
            part.hide_render = skip
            part.hide_set(skip)
            part.rotation_euler = rotation.to_euler()
            part.location = rotation @ (centre + Vector((x, row, z+24))) + eye*(.06 if part == obj else 0)
    bpy.context.view_layer.update()
    if view == "plan" and len(boxes) != 25:
        raise ValueError("Plan must show every destination")


if __name__ == "__main__":
    scene = bpy.context.scene
    folder = Path(__file__).resolve().parents[1] / "docs" / "renders" / "final-refinement"
    folder.mkdir(parents=True, exist_ok=True)
    # Keep the four approved reference renders intact.
    for name in ("c-block", "plan"):
        arrange(scene, name)
        scene.render.filepath = str(folder / (name + "-corrected.png"))
        bpy.ops.render.render(write_still=True)
