"""Metric UV projection and embedded PBR textures, built in Blender's bundled Python."""
import json
from pathlib import Path
import struct
import tempfile
import zlib

import bpy
import numpy as np
from mathutils import Vector
from facility_plan import SOLAR


ROOT = Path(__file__).resolve().parent / "materials"
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
# texture name, repeat length in metres, optional target sRGB tint
SURFACES = {
    "Brick": ("red_brick_03", 1.62, None),
    "Clay brick": ("red_brick_03", 1.62, (176,91,63)),
    "Ivory": ("concrete_wall_004", 2.7, (241,227,198)),
    "Light stone": ("concrete_wall_004", 3.3, (215, 187, 147)),
    "Sandstone": ("concrete_wall_004", 2.5, (189, 143, 95)),
    "Plaster": ("concrete_wall_004", 3.3, (236, 224, 203)),
    "Asphalt": ("asphalt_02", 4, None),
    "Candidate walkway": ("pavement_02", 1.68, (216, 205, 182)),
    "Campus": ("aerial_grass_rock", 20, (139, 155, 99)),
    "Lawn": ("aerial_grass_rock", 13, (105, 139, 67)),
    "Sage": ("aerial_grass_rock", 11, (122, 149, 69)),
    "Bark": ("tree_small_02", 1.3, None),
}
FOLIAGE = {"Leaf", "Pine", "Olive", "Blossom", "Hedge"}


def source(key, channel):
    return ROOT / MANIFEST[key]["files"][channel].split("/")[-1]


def pixels(path, n):
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    image.scale(n, n)
    buf = np.empty(n*n*4, dtype=np.float32)
    image.pixels.foreach_get(buf)
    bpy.data.images.remove(image)
    return buf.reshape(n,n,4)*255


def packed(name, rgb, raw=False):
    """Encode an 8-bit RGB(A) texture with an explicit alpha channel when needed."""
    if name in bpy.data.images:
        return bpy.data.images[name]
    data = np.clip(rgb, 0, 255).astype(np.uint8)
    h,w,c = data.shape

    def chunk(kind, body):
        return struct.pack(">I", len(body))+kind+body+struct.pack(">I", zlib.crc32(kind+body))

    rows = b"".join(b"\0"+line.tobytes() for line in data[::-1])
    header = struct.pack(">IIBBBBB", w,h,8,6 if c == 4 else 2,0,0,0)
    png = b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", header)+chunk(b"IDAT", zlib.compress(rows))+chunk(b"IEND", b"")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / name
        path.write_bytes(png)
        img = bpy.data.images.load(str(path))
        if raw:
            img.colorspace_settings.name = "Non-Color"
        img.pack()
        img.filepath = "//baked/" + name
    return img


def texture(mat, img, input_name):
    tree = mat.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    shader = tree.nodes.get("Principled BSDF")
    target = shader.inputs[input_name]
    link = tree.links.new
    if input_name == "Normal":
        node.location = (-1000,-670)
        normal = tree.nodes.new("ShaderNodeNormalMap")
        normal.location = (-650,-670)
        normal.inputs["Strength"].default_value = .52
        link(node.outputs[0], normal.inputs["Color"])
        link(normal.outputs[0], target)
    elif input_name == "Roughness":
        node.location = (-1000,-310)
        split = tree.nodes.new("ShaderNodeSeparateColor")
        split.location = (-650,-310)
        link(node.outputs[0], split.inputs[0])
        link(split.outputs["Green"], target)
    else:
        node.location = (-750,180)
        link(node.outputs[0], target)
        if mat.name in FOLIAGE:
            link(node.outputs["Alpha"], shader.inputs["Alpha"])
            mat.surface_render_method = "DITHERED"


def detail_maps(mat, key):
    normal = key + "-normal.png"
    rough = key + "-orm.png"
    if normal not in bpy.data.images:
        packed(normal, pixels(source(key,"nor_gl"), 512)[:,:,:3], True)
        values = pixels(source(key,"Rough"), 512)[:,:,0]
        packed(rough, np.stack([values*0+255, values, values*0], axis=2), True)
    texture(mat, bpy.data.images[normal], "Normal")
    texture(mat, bpy.data.images[rough], "Roughness")


def roof_map(ring, name):
    # Baked flashing, weathering and edge shadows avoid lifting the measured roof plane.
    n = 512
    x,y = np.array(ring).T
    size = max(np.ptp(x), np.ptp(y)) + 2
    x0,y0 = min(x)-1, min(y)-1
    v,u = np.mgrid[:n,:n].astype(np.float32)
    xx,yy = x0+(u+.5)*size/n, y0+(v+.5)*size/n
    distance = np.full_like(xx, size)
    for (a,b),(c,d) in zip(ring, ring[1:]+ring[:1]):
        dx,dy = c-a,d-b
        t = np.clip(((xx-a)*dx+(yy-b)*dy)/(dx*dx+dy*dy),0,1)
        distance = np.minimum(distance, np.hypot(xx-a-t*dx, yy-b-t*dy))
    noise = pixels(source("asphalt_02","Diffuse"), n)[:,:,0]
    grey = 152 + (noise-noise.mean())*.45
    grey -= 19*((xx%3.4<.1) | (yy%5.2<.1))
    grey -= 49*np.exp(-distance*.95)
    grey[distance<.81] -= 22
    grey[distance<.45] = 222
    grey[distance<.14] = 109
    tint = {"B02":(1.04,.99,.92), "B07":(.79,.86,.92), "B09":(1,.91,.78),
            "B10":(.78,.89,.96), "B15":(1.07,.89,.75), "B16":(.91,.93,.93),
            "B17":(1.16,1.08,.94), "B21":(.83,.82,.81), "B22":(1.31,1.23,1.06),
            "F18":(.63,.83,.78), "F08":(.94,.69,.56), "F24":(.94,.69,.56)}
    rgb = grey[:,:,None] * np.array(tint.get(name,(1.07,1,.92)))
    if name in SOLAR:
        # Bake repeated blue-glass modules into the roof, retaining the source height.
        t = np.radians(SOLAR[name])
        c,s = np.cos(t),np.sin(t)
        a,b = (xx-x.mean())*c+(yy-y.mean())*s, (yy-y.mean())*c-(xx-x.mean())*s
        u,v = a%2, b%3
        cx,cy = xx-(u-1)*c+(v-1.5)*s, yy-(u-1)*s-(v-1.5)*c
        safe = (cx > -76 if name=="B02" else abs(a-u+1)<18) & (abs(b-v+1.5)<16)
        for (x1,y1),(x2,y2) in zip(ring, ring[1:]+ring[:1]):
            dx,dy = x2-x1,y2-y1
            f = np.clip(((cx-x1)*dx+(cy-y1)*dy)/(dx*dx+dy*dy),0,1)
            safe &= np.hypot(cx-x1-f*dx,cy-y1-f*dy)>3
        panel = safe & (v<2.42) & (a%14<12)
        rgb[panel] = [119,147,166]
        rgb[panel & (v>.14) & (v<2.3) & (u>.14)] = [38,65,91]
        rgb[panel & (abs(v-1.2)<.065)] = [74,96,118]
    return packed(name+".png",rgb), (x0,y0,size)


def leaves():
    # Recombine the two CC0 leafy sprigs into a cutout branch cluster.
    n = 512
    tex = pixels(source("tree_small_02","leaves_diff"), n)
    alpha = pixels(source("tree_small_02","leaves_alpha"), n)[:,:,0]
    v,u = np.mgrid[:n,:n]/n
    canopy = np.zeros((n,n,4))
    for i, angle in enumerate((-.91,.86,-.5,.45,-.23,.1)):
        dx,dy = u-.5,v-.06
        x = (dx*np.cos(angle)-dy*np.sin(angle))/.37+.5
        y = (dy*np.cos(angle)+dx*np.sin(angle))/(.55 if i<2 else .9)
        a = (np.clip(x,0,1)*.45*n).astype(int)
        b = (np.clip(y,0,.999)*n).astype(int)
        mask = (x>0)&(x<1)&(y>0)&(y<1)&(alpha[b,a]>120)
        canopy[mask,:3] = tex[b[mask],a[mask],:3]*(.85+i*.10)
        canopy[mask,3] = 255
    lum = canopy[:,:,1]
    for key,tint in {"Leaf":(.63,.98,.42), "Olive":(1.01,1.12,.57),
                     "Pine":(.38,.74,.53), "Blossom":(1.56,.68,.86),
                     "Hedge":(.46,.81,.36)}.items():
        rgba = canopy.copy()
        rgba[:,:,:3] = (lum[:,:,None]+26)*tint
        mat = bpy.data.materials[key]
        texture(mat, packed(key+".png",rgba), "Base Color")


def ground_map(buildings, traces):
    """Bake contextual paving, planted ground and path edging as a single site UV tile."""
    w,h = 2048,1344
    step = .20
    x0,y0 = -360,-164
    v,u = np.mgrid[:h,:w].astype(np.float32)
    x,y = (u+.5)*step+x0, (v+.5)*step+y0

    def distances(lines):
        distance = np.full_like(x, 100)
        for line in lines:
            for p,q in zip(line,line[1:]):
                a,b = p[:2]
                c,d = q[:2]
                dx,dy = c-a,d-b
                bounds = np.s_[max(0,int((min(b,d)-y0-10)/step)):int((max(b,d)-y0+10)/step),
                               max(0,int((min(a,c)-x0-10)/step)):int((max(a,c)-x0+10)/step)]
                px,py = x[bounds]-a,y[bounds]-b
                t = np.clip((px*dx+py*dy)/(dx*dx+dy*dy),0,1)
                distance[bounds] = np.minimum(distance[bounds],np.hypot(px-t*dx,py-t*dy))
        return distance

    paths = distances(traces.values())
    walls = distances([b["footprint_m"]+b["footprint_m"][:1] for b in buildings])
    texture = pixels(source("aerial_grass_rock","Diffuse"),1024)[:,:,1]
    # Blend two spatial scales and rotated samples to break up tiling.
    def sample(px,py,s):
        return texture[(py*s).astype(int)%1024,(px*s).astype(int)%1024] - texture.mean()
    noise = .34*sample(x,y,45)+.32*sample(x+y,y-x,12)+.32*sample(x,y,5)
    # Blend broad patches and small tufts using the same grass samples in both exports.
    patch = np.clip(sample(x+y*.43,y-x*.43,1.85)/43,-1,1)
    rgb = noise[:,:,None]+np.array([111,143,79],dtype=np.float32)
    rgb += patch[:,:,None]*[26,16,6]
    courts = (walls < 4.1) | ((x > -16)&(abs(y)<8)) | ((x < -263)&(y < -120))
    paving = 175 + .3*noise - 15*((x%2.1<.17)|(y%2.1<.17))
    rgb[courts] = paving[courts,None] + [9,6,0]
    rgb[(walls>3.75)&(walls<4.1)] = [124,121,104]
    rgb[paths<1.42] = [132,121,99]
    rgb[paths<1.18] = [94,88,75]
    rgb -= 48*np.exp(-walls[:,:,None]*1.1)
    mat = bpy.data.materials["Campus"]
    mat["ground_uv"] = (x0,y0,w*step,h*step)
    texture_node = packed("E9-ground.png",rgb)
    texture_for_base = mat.node_tree.nodes.new("ShaderNodeTexImage")
    texture_for_base.image = texture_node
    texture_for_base.location = (-750,180)
    mat.node_tree.links.new(texture_for_base.outputs[0],
                             mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    detail_maps(mat,"aerial_grass_rock")


def project(mesh):
    """World-scale box UVs on solids, local tangent projection on facade edges."""
    layer = mesh.uv_layers.active or mesh.uv_layers.new()
    for poly in mesh.polygons:
        mat = mesh.materials[poly.material_index]
        if mat.name in FOLIAGE:
            for i,uv in zip(poly.loop_indices, ((0,0),(1,0),(1,1),(0,1))):
                layer.data[i].uv = uv
            continue
        n = poly.normal
        tangent = Vector((-n.y,n.x,0)).normalized()
        for i in poly.loop_indices:
            p = mesh.vertices[mesh.loops[i].vertex_index].co
            if "ground_uv" in mat:
                a,b,s,t = mat["ground_uv"]
                uv = ((p.x-a)/s,(p.y-b)/t)
            elif "roof_uv" in mat:
                a,b,size = mat["roof_uv"]
                uv = ((p.x-a)/size,(p.y-b)/size)
            elif mat.name in SURFACES:
                length = SURFACES[mat.name][1]
                uv = (p.x,p.y) if abs(n.z)>.65 else (p.dot(tangent),p.z)
                uv = (uv[0]/length, uv[1]/length)
            else:
                uv = (p.x+p.z,p.y)
            layer.data[i].uv = uv


def apply(scene, buildings, traces):
    ground_map(buildings, traces)
    for name,(asset, _, tint) in SURFACES.items():
        if name=="Campus":
            continue
        mat = bpy.data.materials[name]
        channel = "branch_diff" if name == "Bark" else "Diffuse"
        path = source(asset, channel)
        if tint:
            lum = pixels(path,512)[:,:,:3].mean(axis=2)
            strength = {"Candidate walkway":1.04,"Clay brick":1.05,"Ivory":.36}.get(name,.67)
            rgb = np.array(tint) + (lum-lum.mean())[:,:,None]*strength
            img = packed(name+".png",rgb)
        else:
            img = bpy.data.images.load(str(path))
            img.pack()
        texture(mat,img,"Base Color")
        if name != "Bark":
            detail_maps(mat, asset)
    leaves()
    # Curves have generated UVs. Use world XY in Cycles, baked metric UVs on export.
    tree = bpy.data.materials["Candidate walkway"].node_tree
    pos = tree.nodes.new("ShaderNodeNewGeometry")
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1/SURFACES["Candidate walkway"][1]
    tree.links.new(pos.outputs["Position"],scale.inputs[0])
    for node in tree.nodes:
        if node.type=="TEX_IMAGE":
            tree.links.new(scale.outputs[0],node.inputs["Vector"])
    for b in buildings:
        key = b["id"]
        roof = bpy.data.materials["Roof"].copy()
        roof.name = "Roof "+key
        image, box = roof_map(b["footprint_m"],key)
        roof["roof_uv"] = box
        texture(roof, image, "Base Color")
        detail_maps(roof,"asphalt_02")
        bpy.data.objects[key].data.materials[1] = roof
    for obj in scene.objects:
        if obj.type == "MESH":
            project(obj.data)
    for name,metal,rough in [("Glass",.35,.145),("Sky glass",.34,.18),("Marine glass",.41,.13),
                              ("Turquoise",.29,.38),("Patina",.4,.36),("Brass",.71,.29),
                              ("Teal tile",.12,.25),("Slate",.47,.38),("Bronze",.63,.32)]:
        bsdf = bpy.data.materials[name].node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    sky = tree.nodes.new("ShaderNodeTexEnvironment")
    sky.image = bpy.data.images.load(str(source("kloofendal_48d_partly_cloudy_puresky","hdri")))
    sky.image.pack()
    sky.location = (-600,0)
    tree.links.new(sky.outputs[0],tree.nodes["Background"].inputs["Color"])
    tree.nodes["Background"].inputs["Strength"].default_value = .54
