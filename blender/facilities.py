"""Editable, provisional facility geometry. All coordinates are in local metres."""
import math

from facility_plan import SITES, SHELLS, SHARED, rect
from site_details import Batch, box, facade, lettering, tube


def place(batch, key, x, y, angle):
    c, s = math.cos(angle), math.sin(angle)
    batch.vertices = [(x+c*a-s*b, y+s*a+c*b, z) for a,b,z in batch.vertices]
    return batch.finish("Facilities", key)


def sign(batch, text, width, y, z):
    box(batch,0,y,z-.47,width,.18,.94,"Slate")
    box(batch,0,y,z-.5,width,.22,.07,"Bronze")
    lettering(batch,lambda x,h,d: (x,y-d,h),text,0,width-.4,z,.11)


def entrance(batch):
    for side in (-1,1):
        x = side*5.9
        box(batch,x,0,0,1.64,2.35,.4,"Light stone")
        box(batch,x,0,.4,1.42,1.97,5.13,"Brick")
        for y in (-1,1):
            box(batch,x,y,.4,.8,.14,4.2,"Sandstone")
            for dx in (-.29,0,.29):
                box(batch,x+dx,y*1.09,.5,.07,.08,4.0,"Bronze")
    box(batch,0,0,4.6,13.8,1.8,1,"Light stone")
    box(batch,0,0,5.6,14,2.4,.2,"Slate")
    sign(batch,"Air University",10,-.94,5.1)


def stripe(batch, x, y, w, d, z=.105):
    batch.face("Limestone",[(x+i*w/2,y+j*d/2,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))])


def sports(batch, w, d, kind, key):
    box(batch,0,0,0,w,d,.07,"Light stone")
    if key == "N11":
        box(batch,0,0,.07,w-.48,d-.48,.03,"Terracotta")
        return
    # A green activity surface without attributing a sport to either complex.
    for i in range(10):
        sw = (w-.8)/10
        box(batch,(i-4.5)*sw,0,.07,sw,d-.8,.03,
            ("Sage" if i%2 else "Lawn") if key == "N23" else ("Turf" if i%2 else "Field"))
    if kind != "futsal":
        for side in (-1,1):
            stripe(batch,0,side*(d/2-.65),w-1.2,.09)
        return
    a,b = w/2-1.4,d/2-1.1
    for side in (-1,1):
        stripe(batch,0,side*b,2*a,.14)
        stripe(batch,side*a,0,.14,2*b)
        stripe(batch,side*(a-3),0,.14,7)
        for end in (-1,1):
            stripe(batch,side*(a-1.5),end*3.5,3,.14)
            box(batch,side*a,end*1.55,.1,.13,.13,2,"Limestone")
            box(batch,side*(a+.45),end*1.55,.1,.9,.09,.08,"Limestone")
            tube(batch,(side*(a+.9),end*1.55,.13),(side*a,end*1.55,2),.04,.04,"Slate")
        box(batch,side*a,0,2, .13,3.23,.13,"Limestone")
    stripe(batch,0,0,.14,2*b)
    for k in range(32):
        batch.face("Limestone",[(r*math.cos(i*math.tau/32),r*math.sin(i*math.tau/32),.11)
                                for i,r in ((k,2.4),(k,2.55),(k+1,2.55),(k+1,2.4))])


def parking(batch, w, d, bikes):
    box(batch,0,0,0,w,d,.08,"Asphalt")
    count,depth = (19,2.6) if bikes else (9,4.6)
    pitch = (w-1.6)/count
    for side in (-1,1):
        y = side*(d/2-.52-depth/2)
        stripe(batch,0,side*(d/2-.52),w-1.5,.09)
        for i in range(count+1):
            stripe(batch,(i-count/2)*pitch,y,.09,depth)
        occupied = (2,3,5,10,13,14,15) if bikes else (1,3,4,7)
        for i in occupied:
            x = (i+.5-count/2)*pitch+.13*side
            paint = ("Limestone","Brick","Slate","Sky glass")[(i+side)%4]
            if bikes:
                for dy in (-.68,.68):
                    tube(batch,(x-.09,y+dy,.42),(x+.09,y+dy,.42),.34,.34,"Slate",8)
                box(batch,x,y,.48,.43,1.1,.34,paint)
                box(batch,x,y-.24,.82,.42,.71,.12,"Slate")
                tube(batch,(x,y+.65,.5),(x,y+.47,1.22),.06,.04,"Bronze")
                box(batch,x,y+.47,1.17,.76,.09,.08,"Slate")
            else:
                for dx in (-.81,.81):
                    for dy in (-1.27,1.27):
                        tube(batch,(x+dx-.1,y+dy,.43),(x+dx+.1,y+dy,.43),.35,.35,"Slate",8)
                box(batch,x,y,.34,1.76,3.95,.66,paint)
                box(batch,x,y-.19,1,1.57,2.25,.45,"Glass")
                box(batch,x,y-.19,1.45,1.54,2.12,.08,paint)
                for dx in (-.58,.58):
                    box(batch,x+dx,y+1.98,.77,.4,.04,.14,"Limestone")
    box(batch,0,d/2-.35,.08,.1,.1,2.45,"Slate")
    sign(batch,"P",1.12,d/2-.46,2.28)


def build_facilities(campus, records):
    additions = []
    ltc = next(b["footprint_m"] for b in campus.data["buildings"] if b["id"] == "B02")
    for node in (*SHARED,*SITES):
        item = records[node]
        key = item["facility_id"]
        batch = Batch()
        kind = item["kind"]
        if node in SHARED:
            # Outward-facing plaques on the existing LTC perimeter, above the path plane.
            edge = {"N03":14, "N04":6, "N05":1}[node]
            (x,y),(u,v) = ltc[edge:edge+2]
            sign(batch,item["name"],9,-.94,7.7)
            obj = place(batch,key,(x+u)/2,(y+v)/2,math.atan2(y-v,x-u))
        else:
            x,y,w,d,angle,h = SITES[node][:6]
            if kind in SHELLS:
                building = dict(id=key, name=item["name"], height_m=h, footprint_m=rect(SITES[node]))
                additions.append(building)
                obj = facade(building,item["navigation_xyz"][:2])
            else:
                if kind == "entrance":
                    entrance(batch)
                elif kind in ("parking","bike_parking"):
                    parking(batch,w,d,kind=="bike_parking")
                else:
                    sports(batch,w,d,kind,node)
                obj = place(batch,key,x,y,math.radians(angle))
        obj["node_id"] = node
        obj["facility_id"] = key
        obj["representation"] = kind
        obj["display_name"] = item["name"]
        if item["building_id"]:
            obj["building_id"] = item["building_id"]
    return additions
