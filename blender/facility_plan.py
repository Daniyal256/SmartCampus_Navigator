"""Visual estimates in local metres. Never write these to the routing bundle."""
import math

from core.coordinates import node_position


# Centre XY, length, width, angle CCW from east, nominal height, type, design evidence.
# The small shells are illustrative envelopes, even when the location pin is known.
SITES = {
    "N01": (-2, 0, 14, 2.4, 90, 5.8, "entrance", "Public entrance at the eastern end of E01."),
    "N06": (-105, 76, 29, 11, 24, None, "bike_parking", "Bike parking beyond the LTC cafe approach."),
    "N08": (-191, 43, 7, 5, 30, 4.9, "shop", "Small shop between NCSA and FMC on sketch."),
    "N11": (-146, -31, 9, 6, 28, None, "recreation", "Arena beside IAA. Activity and enclosure unresolved."),
    "N12": (-244, 34, 11, 9, 30, 8.4, "block", "Mini Block near the north side of B Block, also named in imagery."),
    "N13": (-268, 31, 8, 5.5, 30, 5.2, "pavilion", "Hall I next to Common Room on sketch. Separation uncertain."),
    "N14": (-269, 16, 8, 5.5, 30, 5.2, "pavilion", "Common Room beside Hall I. Separation uncertain."),
    "N18": (-171, -64, 18, 12, -60, 6.0, "cafe", "Cafe between Admin and Tuck Shop. Canopy or building unresolved."),
    "N19": (-248, -98, 30, 16, 12, None, "futsal", "Futsal between A Block and Sports Complex 1."),
    "N20": (-237, -134, 25, 16, 6, None, "recreation", "Open recreation area beyond futsal, near parking."),
    "N23": (-287, 6, 28, 16, 30, None, "recreation", "Sports Complex 2 between Masjid and Hall I. Striped surface cue only."),
    "N24": (-141, -52, 9, 5, -60, 4.9, "shop", "Small shop between Cafe and IAA, beside the garden approach."),
    "N25": (-292, -131, 25, 16, 23, None, "parking", "Parking at the C Block end of campus."),
}
# Associations only. These anchors do not describe indoor partitions or entrances.
SHARED = {"N03": (-60, 5), "N04": (-67, 47), "N05": (-89, 24)}
SOLAR = {"B02": -14, "B15": 30, "B16": 31}
SHELLS = {"block", "pavilion", "shop", "cafe"}
NAMES = {"N13":"Hall I", "N24":"Tuck Shop"}


def rect(site, margin=0):
    x,y,w,d,angle = site[:5]
    a = math.radians(angle)
    c,s = math.cos(a), math.sin(a)
    return [[x+i*c-j*s,y+i*s+j*c] for i,j in (
        (-w/2-margin,-d/2-margin),(w/2+margin,-d/2-margin),
        (w/2+margin,d/2+margin),(-w/2-margin,d/2+margin))]


def mean_coordinate(values):
    # Match Blender's bundled Python 3.11 and the project's Python 3.12.
    # Built-in sum changed its floating-point algorithm between these versions.
    total = 0.0
    for value in values:
        total += value
    return total / len(values)


def inventory(campus, register):
    supported = {register[b["id"]]["entrance_node"]: b for b in campus.data["buildings"]}
    records = {}
    for key, node in campus.nodes.items():
        if node["kind"] != "destination":
            continue
        name = NAMES.get(key,node["name"])
        item = dict(node_id=key, name=name, dataset_name=node["name"],
                    navigation_xyz=list(node_position(node)), building_id=None, facility_id="F"+key[1:])
        if key in supported:
            b = supported[key]
            code = b["id"]
            row = register[code]
            x,y = zip(*b["footprint_m"])
            xy = (-45,23) if key=="N02" else (mean_coordinate(x),mean_coordinate(y))
            item.update(kind="building", building_id=code, source="metadata.json and building_dimensions.csv",
                        dimensions_m=[float(row["length_m"]),float(row["width_m"])],
                        height_m=b["height_m"], anchor_xyz=[*xy,b["height_m"]],
                        evidence=row["source"], confidence="mapped outline; estimated height",
                        solar_illustration=code in SOLAR, limitations="2023 model estimate. Door and facade unverified.")
            if code == "B22":
                item["roof_detail"] = dict(id="B22 roof ornaments", dome_extra_m=11.5,
                                           minaret_extra_m=17, top_m=36.5, illustrative=True)
                item["limitations"] += (" Arches, pattern, palette, dome and minaret are illustrative."
                                        " No verified exterior photograph.")
        elif key in SHARED:
            item.update(kind="shared_poi", building_id="B02", dimensions_m=None, height_m=None,
                        anchor_xyz=[*SHARED[key],12], source="Numbered sketch and B02 outline",
                        evidence="Connected LTC outline; building register requests shared-use review.",
                        confidence="provisional association",
                        limitations="Signage only. No indoor extent, floor, exact door or indoor route inferred.")
        else:
            x,y,w,d,angle,h,kind,evidence = SITES[key]
            if kind in SHELLS:
                item["building_id"] = item["facility_id"]
            item.update(kind=kind, dimensions_m=[w,d], height_m=h, rotation_degrees=angle,
                        anchor_xyz=[x,y,h or .12], envelope_xy_m=rect(SITES[key]),
                        source="Illustrative layout near E-9 pins using numbered sketch and workbook context",
                        evidence=evidence, confidence="low for physical geometry",
                        limitations="Design dimensions only. Location, boundaries, height and use await field review.")
        records[key] = item
    return dict(schema_version=1, campus_id="e9", units="metres", origin="N01",
                status="Unverified visual simulation. Use navigation_xyz only for routing.",
                axes=["east","north","up"], destinations=records,
                decoration="Landscaping, furnishings, vehicles, signage and surface markings are illustrative.",
                rooftop="B02, B15 and B16: representative array patterns only. No measured counts or specifications.")


def inside(p, ring):
    x,y = p[:2]
    return sum((a[1]>y)!=(b[1]>y) and x<a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
               for a,b in zip(ring,ring[1:]+ring[:1])) % 2 == 1


def intersect_rect(site, a, b, margin):
    """Separating-axis test including a safety envelope around the visual site."""
    x,y,w,d,angle = site[:5]
    t = math.radians(angle)
    c,s = math.cos(t),math.sin(t)
    def local(p):
        return (p[0]-x)*c+(p[1]-y)*s,(p[1]-y)*c-(p[0]-x)*s
    l,m = local(a)
    r,n = local(b)
    u,v = w/2+margin,d/2+margin
    return (max(l,r)>=-u and min(l,r)<=u and max(m,n)>=-v and min(m,n)<=v
            and abs(l*n-m*r)<=abs(n-m)*u+abs(r-l)*v)


def check_layout(campus, traces):
    occupied = [(b["id"], b["footprint_m"]) for b in campus.data["buildings"]]
    for key, site in SITES.items():
        # The entrance lintel spans E01 above the walking plane. Check each pier separately.
        parts = [site] if key!="N01" else [(-2,y,2.4,1.7,0) for y in (-5.9,5.9)]
        margin = 1.4 if site[6] in SHELLS else 0
        for part in parts:
            for edge, points in traces.items():
                if any(intersect_rect(part,a,b,1.02+margin) for a,b in zip(points,points[1:])):
                    raise ValueError(f"{key} conflicts with {edge}")
            for other, ring in occupied:
                if inside(part,ring) or any(intersect_rect(part,a,b,margin+.4)
                                            for a,b in zip(ring,ring[1:]+ring[:1])):
                    raise ValueError(f"{key} conflicts with {other}")
            occupied.append((key,rect(part,margin)))
