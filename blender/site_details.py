"""Illustrative surface details only. Dimensions below are design choices in metres."""
import math
from random import Random

import bpy
from mathutils import Vector
from mathutils.geometry import convex_hull_2d, intersect_point_tri_2d, tessellate_polygon
from facility_plan import SITES, SHELLS, rect


# Accent, nominal bay spacing, glazing fraction, vertical pier interval.
STYLES = {
    "B02": ("Brick", 4.5, .73, 3), "B07": ("Bronze", 3.3, .84, 2),
    "B09": ("Slate", 3.1, .62, 2), "B10": ("Slate", 2.6, .93, 5),
    "B15": ("Brick", 3.8, .67, 2), "B16": ("Sandstone", 4.6, .78, 3),
    "B17": ("Sandstone", 3.9, .82, 4), "B21": ("Brick", 3.4, .61, 2),
    "B22": ("Sandstone", 3.2, .40, 1),
    "F08": ("Brick", 2.8, .85, 3), "F12": ("Brick", 3.2, .7, 2),
    "F13": ("Sandstone", 3.5, .71, 2), "F14": ("Bronze", 2.9, .78, 3),
    "F18": ("Sandstone", 2.85, .86, 3), "F24": ("Brick", 2.75, .86, 3),
}


class Batch:
    """One editable mesh per building or landscape layer, with shared material slots."""
    def __init__(self):
        self.vertices, self.faces, self.slots, self.colors = [], [], [], []

    def face(self, color, points):
        if color not in self.slots:
            self.slots.append(color)
        start = len(self.vertices)
        self.vertices.extend(points)
        self.faces.append(tuple(range(start, len(self.vertices))))
        self.colors.append(self.slots.index(color))

    def finish(self, group, key):
        mesh = bpy.data.meshes.new(key)
        mesh.from_pydata(self.vertices, [], self.faces)
        for name in self.slots:
            mesh.materials.append(bpy.data.materials[name])
        for face, index in zip(mesh.polygons, self.colors):
            face.material_index = index
        if mesh.validate(verbose=True):
            raise ValueError(key + " invalid detail mesh")
        mesh.update()
        obj = bpy.data.objects.new(key, mesh)
        bpy.data.collections[group].objects.link(obj)
        obj["illustrative"] = True
        return obj


def lettering(batch, xyz, name, centre, width, z, depth):
    """Tessellate short architectural signs into their owning mesh."""
    font = bpy.data.curves.new("Sign", "FONT")
    font.body = name.upper()
    font.align_x = font.align_y = "CENTER"
    font.space_character = 1.18
    font.resolution_u = 3
    obj = bpy.data.objects.new("Sign", font)
    bpy.context.scene.collection.objects.link(obj)
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    scale = min(.78, width/max(obj.dimensions.x, .01))
    for tri in mesh.loop_triangles:
        if tri.area > 1e-7:
            batch.face("Limestone", [xyz(centre+mesh.vertices[i].co.x*scale,
                       z+mesh.vertices[i].co.y*scale, depth) for i in tri.vertices])
    evaluated.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(font)


def facade(building, pin):
    key = building["id"]
    h = building["height_m"]
    accent, spacing, fraction, interval = STYLES[key]
    ring = [Vector(p) for p in building["footprint_m"]]
    if sum(a.cross(b) for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
        ring.reverse()
    sides = list(zip(ring, ring[1:] + ring[:1]))
    # Accent the nearest usable edge. This is a visual cue, not a verified door.
    entry = min((i for i, (a, b) in enumerate(sides) if (b-a).length >= 6),
                key=lambda i: ((sides[i][0]+sides[i][1])/2 - Vector(pin)).length)
    batch = Batch()
    if key.startswith("F"):
        # Keep each provisional shell and its trim in one removable mesh.
        batch.face("Plaster", [(*p,0) for p in reversed(ring)])
        batch.face("Roof", [(*p,h) for p in ring])
        for a,b in sides:
            batch.face("Brick" if key in ("F08","F12","F24") else "Plaster",
                       [(*a,0),(*b,0),(*b,h),(*a,h)])
    for i, (a, b) in enumerate(sides):
        length = (b-a).length
        u = (b-a).normalized()
        normal = Vector((u.y, -u.x))

        def xyz(s, z, depth):
            p = a + u*s + normal*depth
            return p.x, p.y, z

        def panel(color, left, right, bottom, top, depth, ledge=False):
            p, q = xyz(left, bottom, depth), xyz(right, bottom, depth)
            r, s = xyz(right, top, depth), xyz(left, top, depth)
            batch.face(color, [p, q, r, s])
            if ledge:
                batch.face(color, [s, r, xyz(right, top, 0), xyz(left, top, 0)])
                batch.face(color, [q, p, xyz(left, bottom, 0), xyz(right, bottom, 0)])
                batch.face(color, [p, s, xyz(left, top, 0), xyz(left, bottom, 0)])
                batch.face(color, [r, q, xyz(right, bottom, 0), xyz(right, top, 0)])

        if length < .55:
            continue
        panel("Slate", .02, length-.02, .02, .53, .06)
        panel(accent, .03, length-.03, h-.85, h-.34, .08)
        panel("Limestone", .015, length-.015, h-.34, h-.1, .36, True)
        batch.face("Limestone", [xyz(.015,h-.1,.36), xyz(length-.015,h-.1,.36),
                                 xyz(length-.015,h,0), xyz(.015,h,0)])
        if length < 2:
            continue
        bays = max(1, round((length-.9)/spacing))
        if i == entry and bays%2 == 0:
            bays += 1
        bay = (length-.9)/bays
        curtain = key == "B10" or (key == "B07" and i%2 == 0)
        if curtain:
            panel("Glass", .09, length-.09, .51, h-.85, .02)
        if key in ("B02","B15","B21"):
            panel("Brick", .08, length-.08, .54, h-.86, .012)
        if key == "B22":
            for level in (.19, .81, .85, .90):
                panel("Bronze", .06,length-.06,h*level,h*level+.18,.25, True)
        # Graphic rhythms on the shell only, no interior storeys.
        bands = 1 if key == "B22" else max(1, round((h-1.2)/3.9))
        step = (h-1.6)/bands
        for k in range(bands):
            z = .65+k*step
            low, high = z+.22*step, z+.79*step
            if key == "B22":
                low, high = .3*h, .74*h
            if curtain:
                low, high = z+.045*step, z+.93*step
            if key == "B16":
                panel("Slate", .1,length-.1,low-.17,high+.17,.022)
            if k and key in ("B02", "B07", "B10", "B17"):
                panel("Limestone", .07, length-.07, z-.18, z+.05, .52, True)
            if key in ("B09","B15","B21"):
                panel("Sandstone", .1,length-.1,low-.25,low-.1,.25, True)
            for j in range(bays):
                centre = .45 + (j+.5)*bay
                half = bay*fraction/2
                x0, x1 = centre-half, centre+half
                if i == entry and j == bays//2 and k == 0:
                    span = min(3.9 if key == "B17" else 3, length*.45)
                    panel("Slate", centre-1.35, centre+1.35, 0, 3.1, .065)
                    panel("Glass", centre-1.2, centre+1.2, .05, 2.87, .09)
                    for dx in (-1.2,0,1.2):
                        panel("Bronze",centre+dx-.05,centre+dx+.05,0,2.93,.125)
                    for dx in (-.16,.16):
                        panel("Limestone",centre+dx-.033,centre+dx+.033,.8,1.5,.18)
                    for sign in (-1,1):
                        x = centre+sign*(span-.32)
                        panel("Limestone", x-.19, x+.19, 0, 3.04, .69, True)
                    panel("Slate",centre-span,centre+span,3.05,3.9,1.35,True)
                    panel("Bronze",centre-span,centre+span,3.9,4,1.38,True)
                    lettering(batch,xyz,"Air University" if key=="B17" else building["name"],
                              centre,span*1.8,3.46,1.365)
                    continue
                panel("Slate", x0-.05, x1+.05, low-.08, high+.08, .045)
                panel("Glass" if (j*7+k+i)%5 else "Sky glass", x0, x1, low, high, .063)
                frame = "Bronze" if key in ("B07","B17","B22") else "Slate"
                panel(frame, centre-.039, centre+.039, low, high, .115)
                panel(frame, x0,x1, high-.49, high-.42, .115)
                if not curtain:
                    depth = .47 if key in ("B02","B16","B21") else .29
                    panel("Limestone", x0-.10,x1+.10,low-.09,low+.035,depth,True)
                    panel("Limestone", x0-.10,x1+.10,high,high+.13,depth,True)
                    for x in (x0,x1):
                        panel("Limestone", x-.07,x+.07,low+.04,high,depth*.71, True)
                else:
                    panel("Bronze", x0-.034,x0+.034,z,z+step,.19,True)
                if key=="B22":
                    for f in range(1,9):
                        bar = low+(high-low)*f/9
                        panel("Bronze",x0,x1,bar,bar+.08,.22)
        for j in range(0, bays+1, interval):
            x = .45 + j*bay
            width = min(.38, .43*bay*(1-fraction))
            panel(accent, x-width, x+width, .54, h-.88, .6 if key!="B10" else .25, True)
        if key in ("B02","B07","B21") and bays>=4:
            for x in (bay*.36,length-bay*.36):
                panel(accent,x-.65,x+.65,.51,h-.25,.74,True)
                for d in (-.38,0,.38):
                    panel("Limestone",x+d-.04,x+d+.04,.65,h-.42,.82,True)
    if key.startswith("F"):
        return batch.finish("Facilities", key)
    obj = batch.finish("Architectural_Details", "Facade " + key)
    obj["building_id"] = key


def segment_distance(p, a, b):
    v = b-a
    t = max(0, min(1, (p-a).dot(v)/v.length_squared))
    return (p-a-t*v).length


def tube(batch, start, end, width, tip, mat, sides=5):
    a, b = Vector(start), Vector(end)
    axis = (b-a).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    radii = [u*math.cos(t)+v*math.sin(t) for t in (i*math.tau/sides for i in range(sides))]
    for i, p in enumerate(radii):
        q = radii[i-1]
        batch.face(mat,[a+q*width,a+p*width,b+p*tip,b+q*tip])
    batch.face(mat,[b+p*tip for p in radii])


def spray(batch, root, angle, width, length, slope, color):
    """An oriented cutout card follows a branch instead of facing the camera."""
    x,y = math.cos(angle),math.sin(angle)
    side = Vector((-y,x,0))*width*.5
    end = root + Vector((x*math.cos(slope),y*math.cos(slope),math.sin(slope)))*length
    batch.face(color,[root-side,root+side,end+side,end-side])


def plant(batch, p, r, height, rng, style):
    x,y = p
    trunk = Vector((x,y,0))
    theta = rng.random()*math.tau
    if style=="Pine":
        tube(batch,trunk,trunk+Vector((0,0,height*.93)),.18,.035,"Bark")
        for k in range(9):
            origin = trunk + Vector((0,0,height*(.21+.088*k)))
            for j in range(7):
                angle = theta+j*.898+k*2.4+rng.uniform(-.25,.25)
                length = r*(1-.085*k)*rng.uniform(.54,1)
                end = origin+Vector((math.cos(angle),math.sin(angle),-.23))*length
                mid = origin.lerp(end,.53)
                spray(batch,origin,angle,length*.64,length,-.28+rng.uniform(-.25,.24),style)
                spray(batch,mid,angle+.22,length*.65,length*.53,.37+rng.uniform(-.21,.4),style)
        for j in range(6):
            spray(batch,trunk+Vector((0,0,height*.8)),theta+j,r*.39,height*.18,1.23,style)
        return
    top = trunk+Vector((r*.05,r*-.06,height*.73))
    tube(batch,trunk,top,r*.082,.055,"Bark",7)
    for k in range(10):
        a = theta+2.39996*k
        branch = trunk.lerp(top,.36+.059*k)
        reach = r*rng.uniform(.35,.52)*(1-.055*k)
        crown = trunk+Vector((reach*math.cos(a),reach*math.sin(a),height*(.46+.043*k)))
        fork = branch.lerp(crown,.57)+Vector((0,0,-.29))
        tube(batch,branch,fork,.09,.066,"Bark",4)
        tube(batch,fork,crown,.066,.02,"Bark",4)
        for j in range(9):
            angle = a + j*2.4 + rng.uniform(-.22,.22)
            spray(batch,crown,angle,r*.94,r*.75,rng.uniform(-.78,1.42),
                  style if j%5 else "Leaf")


def box(batch, x,y,z, w,d,h, mat):
    base = [Vector((x+i*w/2,y+j*d/2,z)) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    top = [v+Vector((0,0,h)) for v in base]
    batch.face(mat,top)
    for i in range(4):
        batch.face(mat,[base[i-1],base[i],top[i],top[i-1]])


def landscape(buildings, traces):
    # Clearance discs enclose the complete crown or lawn, not just its centre.
    rings = [[Vector(p) for p in b["footprint_m"]] for b in buildings]
    rings.extend([Vector(p) for p in rect(site,1.4 if site[6] in SHELLS else 0)]
                 for site in SITES.values())
    edges = [(a, b) for ring in rings for a, b in zip(ring, ring[1:]+ring[:1])]
    triangles = [tuple(ring[i] for i in tri) for ring in rings
                 for tri in tessellate_polygon([ring])]
    segments = [(Vector(a[:2]), Vector(b[:2])) for line in traces.values()
                for a, b in zip(line, line[1:])]
    points = [p for ring in rings for p in ring] + [a for a, _ in segments] + [Vector((0, 0))]
    hull = [points[i] for i in convex_hull_2d(points)]
    border = list(zip(hull, hull[1:] + hull[:1]))

    def clearance(p):
        if any(intersect_point_tri_2d(p, *tri) for tri in triangles):
            return 0
        return min(min(segment_distance(p, a, b) for a, b in edges)-1,
                   min(segment_distance(p, a, b) for a, b in segments)-2.7)

    rng = Random(49)
    foliage = Random(2026)
    lawns, trees = Batch(), Batch()
    planted = []
    # Small planted courtyards only. Leave larger open spaces unpartitioned.
    sites = [(-155,-5), (-161,-35), (-196,-14), (-205,-88),
             (-112,49), (-118,26), (-150,9), (-175,-31), (-200,-37)]
    for i, site in enumerate(sites):
        p = Vector(site)
        r = min(13, clearance(p)-.25)
        if r < 3 or any((p-q).length < r+s for q, s in planted):
            continue
        planted.append((p, r))
        def rounded(t):
            return math.copysign(abs(t)**.45, t)
        angles = [math.tau*k/24 for k in range(24)]
        lawn = [(p.x+r*.78*rounded(math.cos(t)), p.y+r*.72*rounded(math.sin(t)), .09)
                for t in angles]
        lawns.face("Lawn" if i%3 else "Sage", lawn)
        outer = [(x+(x-p.x)*.055,y+(y-p.y)*.055,.09) for x,y,z in lawn]
        for j in range(24):
            a,b = outer[j-1], outer[j]
            lawns.face("Light stone",[a,b,lawn[j],lawn[j-1]])
            lawns.face("Slate",[(a[0],a[1],0),(b[0],b[1],0),b,a])
        # Small planted borders and benches share the lawn's clearance envelope.
        for j in range(int(r*1.65)):
            shrub = Vector((p.x-.52*r+j*.61,p.y+.47*r,.10))
            for k in range(9):
                spray(trees,shrub,k*2.4,.91,foliage.uniform(.74,1.23),
                      foliage.uniform(.68,1.54),"Blossom" if i%4==0 else "Hedge")
        if r>5:
            x,y = p.x,p.y-r*.56
            for dx in (-.7,.7):
                box(lawns,x+dx,y,.09,.12,.5,.42,"Slate")
            for dz in (0,.21,.42):
                box(lawns,x,y+.2,.5+dz,2.05,.12,.16,"Bronze")
            box(lawns,x,y,.49,2.05,.55,.1,"Bronze")
            pole = (x+r*.45,y,0)
            tube(lawns,pole,(*pole[:2],3.6),.087,.055,"Slate")
            tube(lawns,(*pole[:2],3.6),(*pole[:2],4.05),.22,.27,"Limestone",8)
            tube(lawns,(*pole[:2],4.05),(*pole[:2],4.14),.31,.25,"Slate",8)
    lawns.finish("Landscape", "Garden patches")

    # Cluster trees near clear path verges. Keep the entrance and parking open.
    centres = []
    candidates = []
    for a, b in segments:
        v = b-a
        n = Vector((-v.y, v.x)).normalized()
        for side in (-1, 1):
            candidates.append((a+b)/2 + side*n*rng.uniform(6.3, 10.5))
    rng.shuffle(candidates)
    # Irregular pockets of mature canopy with gaps for views across the site.
    groves = [(-152,26),(-178,-28),(-110,-38),(-221,-81),(-298,-34),(-77,-18),
              (-319,-80),(-270,-111),(-304,-114),(-216,-111),(-134,62),(-251,30)]
    candidates[:0] = [Vector((rng.gauss(x,9),rng.gauss(y,8)))
                      for _ in range(24) for x,y in groves]
    perimeter = Random(67)
    candidates.extend(Vector((perimeter.uniform(-333,-24),perimeter.uniform(-121,74))) for _ in range(840))
    for p in candidates:
        if p.x > -20 or p.y < -118 or any((b-a).cross(p-a) < -6*(b-a).length for a,b in border):
            continue
        if any((p-q).length < 6.8 for q in centres):
            continue
        r = min(rng.uniform(2.65, 5.1),clearance(p)/1.46)
        if r < 1.94:
            continue
        if any((p-q).length < size+r for q,size in planted):
            continue
        centres.append(p)
        style = rng.choice(["Leaf","Leaf","Olive","Pine","Blossom","Leaf"])
        height = rng.uniform(6.5,10)+.95*r if style != "Blossom" else rng.uniform(4,6)
        plant(trees,p,r,height,foliage,style)
        if len(centres) == 98:
            break
    trees.finish("Landscape", "Tree group")
    print(f"Landscape: {len(centres)} trees")
