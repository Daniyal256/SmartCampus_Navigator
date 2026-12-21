"""Illustrative surface details only. Dimensions below are design choices in metres."""
import math
from random import Random

import bpy
from mathutils import Vector
from mathutils.geometry import convex_hull_2d, intersect_point_tri_2d, tessellate_polygon


# Accent, nominal bay spacing, glazing fraction, vertical pier interval.
STYLES = {
    "B02": ("Brick", 3.6, .78, 3), "B07": ("Sandstone", 3.3, .84, 2),
    "B09": ("Slate", 3.1, .64, 2), "B10": ("Slate", 2.6, .91, 5),
    "B15": ("Brick", 3.3, .68, 2), "B16": ("Sandstone", 3.6, .75, 3),
    "B17": ("Brick", 3.9, .86, 4), "B21": ("Brick", 3.4, .66, 2),
    "B22": ("Sandstone", 3.0, .38, 1),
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
        bay = (length-.9)/bays
        # Graphic rhythms on the shell only, no interior storeys.
        bands = 1 if key == "B22" else max(1, round((h-1.2)/3.9))
        step = (h-1.6)/bands
        for k in range(bands):
            z = .65+k*step
            low, high = z+.22*step, z+.79*step
            if key == "B22":
                low, high = .3*h, .74*h
            if k and key in ("B02", "B07", "B10", "B17"):
                panel("Limestone", .07, length-.07, z-.18, z+.05, .16, True)
            for j in range(bays):
                centre = .45 + (j+.5)*bay
                half = bay*fraction/2
                x0, x1 = centre-half, centre+half
                if i == entry and j == bays//2 and k == 0:
                    panel(accent, centre-bay*.49, centre+bay*.49, 0, 3.65, .12)
                    panel("Slate", centre-1, centre+1, 0, 3.1, .14)
                    panel("Glass", centre-.85, centre+.85, .05, 2.87, .15)
                    panel("Limestone", centre-.05, centre+.05, 0, 2.9, .16)
                    panel("Slate", centre-1.65, centre+1.65, 3.1, 3.32, .72, True)
                    continue
                panel("Slate", x0-.05, x1+.05, low-.08, high+.08, .025)
                panel("Glass" if (j+k)%4 else "Sky glass", x0, x1, low, high, .04)
                if half > 1:
                    panel("Slate", centre-.038, centre+.038, low, high, .06)
        for j in range(0, bays+1, interval):
            x = .45 + j*bay
            width = min(.38, .43*bay*(1-fraction))
            panel(accent, x-width, x+width, .54, h-.88, .18, True)
    obj = batch.finish("Architectural_Details", "Facade " + key)
    obj["building_id"] = key


def segment_distance(p, a, b):
    v = b-a
    t = max(0, min(1, (p-a).dot(v)/v.length_squared))
    return (p-a-t*v).length


def landscape(buildings, traces):
    # Clearance discs enclose the complete crown or lawn, not just its centre.
    rings = [[Vector(p) for p in b["footprint_m"]] for b in buildings]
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
    lawns, trees = Batch(), Batch()
    planted = []
    # Rounded garden patches in open spaces on the numbered sketch.
    sites = [(-155,-5), (-161,-35), (-196,-14), (-166,-66), (-145,-56),
             (-205,-88), (-184,-88), (-243,-97), (-257,-88), (-77,-12),
             (-112,49), (-118,26), (-233,-33), (-150,9), (-175,-31),
             (-200,-37), (-83,-38), (-259,-103), (-278,-22)]
    for i, site in enumerate(sites):
        p = Vector(site)
        r = min(13, clearance(p)-.25)
        if r < 3 or any((p-q).length < r+s for q, s in planted):
            continue
        planted.append((p, r))
        def rounded(t):
            return math.copysign(abs(t)**.45, t)
        angles = [math.tau*k/24 for k in range(24)]
        lawn = [(p.x+r*.78*rounded(math.cos(t)), p.y+r*.72*rounded(math.sin(t)), .015)
                for t in angles]
        lawns.face("Lawn" if i%3 else "Sage", lawn)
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
    for p in candidates:
        if p.x > -20 or p.y < -115 or any((b-a).cross(p-a) < 0 for a,b in border):
            continue
        if any((p-q).length < 8 for q in centres):
            continue
        r = rng.uniform(1.85, 3.25)
        if clearance(p) < r+.15:
            continue
        centres.append(p)
        x, y = p
        height = rng.uniform(5.8, 9.4)
        color = rng.choice(["Olive", "Pine", "Leaf"])
        def ring(z, radius, phase=0):
            ts = [math.tau*k/7+phase for k in range(7)]
            return [(x+radius*math.cos(t), y+radius*math.sin(t), z) for t in ts]

        def join(low, high, mat):
            for i in range(7):
                j = (i+1)%7
                trees.face(mat, [low[i], low[j], high[j], high[i]])
        join(ring(0,.23), ring(height*.55,.15), "Bark")
        low, mid, top = ring(height*.34,r*.58), ring(height*.61,r,.21), ring(height*.91,r*.66)
        join(low, mid, color)
        join(mid, top, color)
        trees.face(color, low[::-1])
        for i in range(7):
            trees.face(color, [top[i-1], top[i], (x,y,height)])
        if len(centres) == 75:
            break
    trees.finish("Landscape", "Tree group")
    print(f"Landscape: {len(planted)} lawns, {len(centres)} trees")
