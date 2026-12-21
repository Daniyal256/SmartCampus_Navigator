"""Illustrative E-9 Masjid treatment. No verified exterior or tower dimensions."""
from math import cos, sin, pi, tau, sqrt
from mathutils import Vector

from site_details import Batch, lettering, tube


def star(batch, xyz, x, z, radius, depth, color):
    points = [xyz(x+cos(i*pi/8)*r,z+sin(i*pi/8)*r,depth)
              for i in range(16) for r in [radius*(.59 if i%2 else 1)]]
    for i,p in enumerate(points):
        batch.face(color,[xyz(x,z,depth),points[i-1],p])


def arch(batch, xyz, panel, x, bottom, spring, radius, depth, door=False):
    """Pointed two-centre arch with an inset reveal and stone surround."""
    def arc(r, d):
        return [xyz(x+r*t,spring+r*sqrt(max(0, 2.25-(abs(t)+.5)**2)),d)
                for t in (i/10 for i in range(-10,11))]

    panel("Glass",x-radius,x+radius,bottom,spring,depth)
    opening, inner, outer = arc(radius,depth), arc(radius,depth+.19), arc(radius+.28,depth+.19)
    for i in range(20):
        batch.face("Glass",[xyz(x,spring,depth),opening[i+1],opening[i]])
        batch.face("Bronze",[opening[i],opening[i+1],inner[i+1],inner[i]])
        batch.face("Light stone" if i%4==0 else "Ivory",
                   [inner[i],inner[i+1],outer[i+1],outer[i]])
    for side in (-1,1):
        a = x+side*(radius+.14)
        panel("Ivory",a-.14,a+.14,bottom,spring,depth+.19,True)
        panel("Sandstone",a-.22,a+.22,spring-.17,spring+.03,depth+.26,True)
    for t in (-.5,0,.5):
        panel("Bronze",x+t*radius-.048,x+t*radius+.048,bottom,spring,depth+.05)
    for z in (spring-.13,bottom+(spring-bottom)*.58):
        panel("Bronze",x-radius,x+radius,z,z+.10,depth+.06)
    star(batch,xyz,x,spring+.56*radius,.44*radius,depth+.07,"Brass")
    star(batch,xyz,x,spring+.56*radius,.28*radius,depth+.08,"Teal tile")
    if door:
        for side in (-1,1):
            a = x+side*.78
            panel("Walnut",a-.75,a+.75,.03,4.05,depth+.09,True)
            for z in (1,3):
                star(batch,xyz,a,z,.54,depth+.11,"Brass")
                star(batch,xyz,a,z,.43,depth+.12,"Walnut")
            panel("Brass",x+side*.18-.04,x+side*.18+.04,1.3,2.1,depth+.15)


def arcade(batch, xyz, panel, length, entry):
    for color,z,h,d in [("Sandstone",.01,.83,.23),("Light stone",.84,.22,.39),
                        ("Light stone",3.72,.24,.23),("Teal tile",16.95,1.32,.12),
                        ("Brass",16.8,.15,.19),("Sandstone",18.27,.37,.27),
                        ("Ivory",18.64,.55,.59),("Teal tile",19.19,.30,.31)]:
        panel(color,.01,length-.01,z,z+h,d,True)
    count = round(length/1.4)
    for i in range(count):
        x = (i+.5)*length/count
        star(batch,xyz,x,17.61,.57,.14,"Ivory")
        star(batch,xyz,x,17.61,.37,.15,"Teal tile")
        star(batch,xyz,x,17.61,.17,.16,"Brass")
    bays = 5 if length<30 else 7
    bay = (length-1.1)/bays
    for i in range(bays):
        x = .55+(i+.5)*bay
        if entry and i==bays//2:
            panel("Sandstone",x-3.55,x+3.55,.02,16.68,.5,True)
            panel("Ivory",x-3.19,x+3.19,.02,16.36,.57)
            panel("Teal tile",x-2.9,x+2.9,.02,16.04,.6)
            arch(batch,xyz,panel,x,0,8.34,2.16,.62,True)
            panel("Brass",x-3.35,x+3.35,12.25,13.77,.72,True)
            panel("Teal tile",x-3.28,x+3.28,12.33,13.69,.74)
            lettering(batch,xyz,"Masjid",x,6,13,.78)
            star(batch,xyz,x,14.95,.91,.78,"Brass")
            star(batch,xyz,x,14.95,.63,.79,"Teal tile")
            for s in (-1,1):
                p = x+s*3.15
                tube(batch,xyz(p,.3,.74),xyz(p,15.95,.74),.27,.22,"Ivory",12)
                for z in (.15,.65,15.48,15.91):
                    panel("Light stone",p-.37,p+.37,z,z+.38,1.12,True)
            continue
        r = min(1.53,bay*.285)
        arch(batch,xyz,panel,x,1.13,8.65,r,.28)
        arch(batch,xyz,panel,x,11.55,13.98,r*.81,.18)
        panel("Light stone",x-r-.33,x+r+.33,11.28,11.54,.52,True)
    for x in (.42,length-.42):
        panel("Sandstone",x-.36,x+.36,.1,16.78,.41,True)
        panel("Ivory",x-.21,x+.21,1.09,16.45,.48)


def roof_features(building):
    batch = Batch()
    h = building["height_m"]
    ring = building["footprint_m"]
    centre = tuple(sum(values)/len(ring) for values in zip(*ring))
    # Offset inside the south-east corner, entirely above the original outline.
    tower = tuple(.74*a+.26*b for a,b in zip(ring[2],centre))

    def band(origin,r1,z1,r2,z2,material,n=16):
        x,y = origin
        def at(i,r,z):
            return (x+r*cos(tau*i/n),y+r*sin(tau*i/n),h+z)
        for i in range(n):
            batch.face(material,[at(i,r1,z1),at(i+1,r1,z1),at(i+1,r2,z2),at(i,r2,z2)])

    def profile(origin, rows, sides):
        for (r,z,_),(rr,zz,mat) in zip(rows,rows[1:]):
            band(origin,r,z,rr,zz,mat,sides)

    profile(centre,[(8.35,0,None),(8.35,.42,"Light stone"),(7.85,.68,"Brass"),
                    (7.85,2.18,"Ivory"),(8,2.32,"Brass"),(8,2.61,"Teal tile"),
                    (7.52,2.74,"Brass")],48)
    for i in range(24):
        a = tau*i/24
        def on_drum(s,z,d):
            return centre[0]+d*cos(a)-s*sin(a),centre[1]+d*sin(a)+s*cos(a),h+z
        star(batch,on_drum,0,1.42,.61,7.87,"Teal tile")
    curve = [(7.54*cos(i*pi/26),2.74+6.6*sin(i*pi/26),"Turquoise") for i in range(13)]
    curve.append((.21,9.40,"Turquoise"))
    dome_start = len(batch.faces)
    profile(centre,curve,48)
    dome_end = len(batch.faces)
    for i in range(16):
        a = i*tau/16
        rib = [(centre[0]+r*cos(a),centre[1]+r*sin(a),h+z) for r,z,_ in curve]
        for p,q in zip(rib,rib[1:]):
            tube(batch,p,q,.062,.062,"Patina",4)
    profile(tower,[(1.95,0,None),(1.95,.47,"Sandstone"),(1.46,.88,"Ivory"),
                   (1.45,1.42,"Teal tile"),(1.45,1.55,"Brass"),(1.24,7.54,"Ivory"),
                   (1.26,7.71,"Brass"),(1.20,8.35,"Ivory"),(1.36,8.51,"Brass"),(1.36,9.03,"Teal tile"),
                   (2.04,9.63,"Light stone"),(2.04,9.86,"Brass"),(1.01,9.87,"Ivory"),
                   (.98,12.81,"Teal tile"),(1.32,13.04,"Brass"),(1.35,13.3,"Ivory"),
                   (1.24,13.85,"Turquoise"),(.84,14.48,"Turquoise"),(.16,15.28,"Turquoise")],16)
    for i in range(12):
        a = i*tau/12
        x,y = tower[0]+1.18*cos(a),tower[1]+1.18*sin(a)
        tube(batch,(x,y,h+9.87),(x,y,h+12.99),.095,.095,"Ivory",6)
        x,y = tower[0]+1.81*cos(a),tower[1]+1.81*sin(a)
        tube(batch,(x,y,h+9.87),(x,y,h+10.75),.06,.06,"Brass",5)
    band(tower,1.84,10.68,1.84,10.8,"Brass",12)
    for origin,base,tip in [(centre,9.4,11.5),(tower,15.28,17)]:
        profile(origin,[(.27,base,None),(.13,base+.34,"Brass"),(.31,base+.58,"Brass"),
                        (.12,base+.86,"Brass"),(.023,tip,"Brass")],12)
    obj = batch.finish("Roof_Details","B22 roof ornaments")
    # Analytic ellipsoid normals keep the highlights smooth in glTF, without
    # smoothing the hard edges on the drum, ribs or the tower.
    mesh = obj.data
    normals = [(0,0,0)]*len(mesh.loops)
    for face in mesh.polygons[dome_start:dome_end]:
        face.use_smooth = True
        for i in face.loop_indices:
            x,y,z = mesh.vertices[mesh.loops[i].vertex_index].co
            normals[i] = Vector(((x-centre[0])/7.54**2,(y-centre[1])/7.54**2,
                                 (z-h-2.74)/6.6**2)).normalized()
    mesh.normals_split_custom_set(normals)
    obj["building_id"] = "B22"
    obj["dome_top_m"] = h+11.5
    obj["minaret_top_m"] = h+17
    obj["source"] = "Illustrative design only. No verified exterior photograph."
