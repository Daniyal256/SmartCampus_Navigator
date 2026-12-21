"""Generate the Member 3 synthetic benchmark campus (CSV bundle).

INVENTED GEOMETRY. This is NOT an Air University map. It exists so the
evaluation pipeline (benchmark, comparison, charts, 2D graph, tests) can run
end-to-end at assignment scale (>=25 locations, >=40 connections) before
Member 2's measured dataset is available. Replace it with the real bundle by
passing ``--dataset <real bundle>`` to the evaluation commands.

Design goals of the layout:
- 37 locations, 52 connections, two multi-floor academic blocks;
- genuine alternative routes (lawn paths vs. main walkway vs. perimeter road);
- a fewest-hops route that is longer than the shortest-distance route;
- stairs, a ramp, lifts and a first-floor skybridge for accessibility cases;
- one dead-end location (sports ground) for blocked/unreachable scenarios.

Walking distances = 3D straight-line distance x a deterministic detour factor
(1.00-1.20), rounded up to 0.1 m, so every edge satisfies the backend's
"distance >= Euclidean distance" A* admissibility check.

Usage:  python -m evaluation.synthetic_campus [--out data/examples/synthetic_benchmark]
"""

import argparse
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "examples" / "synthetic_benchmark"
FLOOR_HEIGHT_M = 3.6

# node_id, name, kind, x, y, floor
NODES = [
    ("gate", "Main gate", "gate", 0, 0, 0),
    ("gate_plaza", "Gate plaza", "junction", 30, 0, 0),
    ("parking_a", "Parking A", "parking", 0, -45, 0),
    ("parking_walk", "Parking walkway", "junction", 30, -45, 0),
    ("main_walk_1", "Main walkway west", "junction", 70, 0, 0),
    ("main_walk_2", "Main walkway centre", "junction", 110, 0, 0),
    ("main_walk_3", "Main walkway east", "junction", 150, 0, 0),
    ("main_walk_4", "Main walkway far east", "junction", 190, 0, 0),
    ("east_gate", "East gate", "gate", 230, 0, 0),
    ("south_road", "Perimeter road south-east", "junction", 230, -95, 0),
    ("admin_junction", "Admin junction", "junction", 30, 30, 0),
    ("admin_entrance", "Admin block entrance", "entrance", 30, 65, 0),
    ("cafeteria", "Cafeteria", "entrance", 110, -40, 0),
    ("cafe_terrace", "Cafeteria terrace", "junction", 150, -40, 0),
    ("sports_ground", "Sports ground", "entrance", 190, -65, 0),
    ("lawn_sw", "Lawn south-west", "junction", 70, 40, 0),
    ("lawn_se", "Lawn south-east", "junction", 150, 40, 0),
    ("lawn_centre", "Central lawn", "junction", 110, 55, 0),
    ("lawn_nw", "Lawn north-west", "junction", 70, 95, 0),
    ("lawn_ne", "Lawn north-east", "junction", 150, 95, 0),
    ("auditorium", "Auditorium entrance", "entrance", 190, 60, 0),
    ("library", "Library entrance", "entrance", 110, 125, 0),
    ("a_entrance", "Block A entrance", "entrance", 70, 125, 0),
    ("a_lobby", "Block A lobby", "junction", 70, 140, 0),
    ("a_lab_g", "Block A ground-floor lab", "lab", 90, 150, 0),
    ("a_landing_1", "Block A first-floor landing", "stairs", 70, 150, 1),
    ("a_lift_1", "Block A lift (first floor)", "junction", 75, 140, 1),
    ("a_lab_1", "Block A first-floor lab", "lab", 90, 160, 1),
    ("b_entrance", "Block B entrance (ramp)", "ramp", 150, 125, 0),
    ("b_lobby", "Block B lobby", "junction", 150, 140, 0),
    ("b_lab_g", "Block B ground-floor lab", "lab", 130, 150, 0),
    ("b_landing_1", "Block B first-floor landing", "stairs", 150, 150, 1),
    ("b_class_1", "Block B first-floor classroom", "classroom", 170, 160, 1),
    ("b_landing_2", "Block B second-floor landing", "stairs", 150, 150, 2),
    ("b_lab_2", "Block B second-floor lab", "lab", 170, 160, 2),
    ("b_lift_1", "Block B lift (first floor)", "junction", 155, 140, 1),
    ("b_lift_2", "Block B lift (second floor)", "junction", 155, 140, 2),
]

# source, destination, connection_type, accessibility, edge_id (optional override)
V, U, N = "verified_step_free", "unknown", "not_step_free"
EDGES = [
    ("gate", "gate_plaza", "walkway", V),
    ("gate", "parking_a", "walkway", V),
    ("parking_a", "parking_walk", "walkway", V),
    ("parking_walk", "gate_plaza", "walkway", V),
    ("gate_plaza", "main_walk_1", "walkway", V),
    ("main_walk_1", "main_walk_2", "walkway", V),
    ("main_walk_2", "main_walk_3", "walkway", V),
    ("main_walk_3", "main_walk_4", "walkway", V),
    ("main_walk_4", "east_gate", "walkway", V),
    ("east_gate", "south_road", "walkway", U),
    ("south_road", "parking_a", "walkway", U),   # long perimeter road: few hops, long distance
    ("gate_plaza", "admin_junction", "walkway", V),
    ("admin_junction", "admin_entrance", "walkway", V),
    ("admin_junction", "lawn_sw", "walkway", U),
    ("admin_entrance", "lawn_nw", "walkway", U),
    ("main_walk_2", "cafeteria", "walkway", V),
    ("cafeteria", "cafe_terrace", "walkway", V),
    ("cafe_terrace", "main_walk_3", "walkway", U),
    ("parking_walk", "cafeteria", "walkway", U),
    ("cafe_terrace", "sports_ground", "walkway", U),  # only access to sports ground
    ("main_walk_1", "lawn_sw", "walkway", V),
    ("main_walk_3", "lawn_se", "walkway", V),
    ("main_walk_4", "auditorium", "walkway", V),
    ("lawn_sw", "lawn_centre", "walkway", U),
    ("lawn_se", "lawn_centre", "walkway", U),
    ("lawn_sw", "lawn_nw", "walkway", V),
    ("lawn_se", "lawn_ne", "walkway", V),
    ("lawn_centre", "library", "walkway", U),
    ("lawn_se", "auditorium", "walkway", U),
    ("auditorium", "lawn_ne", "walkway", U),
    ("lawn_nw", "a_entrance", "walkway", V),
    ("lawn_ne", "b_entrance", "ramp", V),
    ("lawn_nw", "library", "stairs", N),
    ("library", "lawn_ne", "walkway", V),
    ("a_entrance", "a_lobby", "walkway", V),
    ("a_lobby", "a_lab_g", "walkway", V),
    ("a_lobby", "a_landing_1", "stairs", N),
    ("a_lobby", "a_lift_1", "elevator", V),
    ("a_landing_1", "a_lab_1", "walkway", V),
    ("a_lift_1", "a_lab_1", "walkway", V),
    ("b_entrance", "b_lobby", "walkway", V),
    ("b_lobby", "b_lab_g", "walkway", V),
    ("b_lobby", "b_landing_1", "stairs", N),
    ("b_landing_1", "b_class_1", "walkway", V),
    ("b_landing_1", "b_landing_2", "stairs", N),
    ("b_landing_2", "b_lab_2", "walkway", V),
    ("b_lobby", "b_lift_1", "elevator", V),
    ("b_lift_1", "b_lift_2", "elevator", V),
    ("b_lift_1", "b_class_1", "walkway", V),
    ("b_lift_2", "b_lab_2", "walkway", V),
    ("a_lab_1", "b_landing_1", "walkway", U),  # first-floor skybridge
    ("a_lab_g", "b_lab_g", "walkway", U),      # ground-floor corridor link
]

QUERIES = [
    ("Q01", "gate", "admin_entrance", "short route"),
    ("Q02", "parking_a", "b_lab_2", "long route, two floors"),
    ("Q03", "east_gate", "a_lab_1", "cross-campus, first floor"),
    ("Q04", "east_gate", "parking_a", "fewest hops (perimeter road) vs shortest distance"),
    ("Q05", "library", "cafeteria", "alternative lawn routes"),
    ("Q06", "a_lab_1", "b_class_1", "first-floor skybridge vs ground floor"),
    ("Q07", "sports_ground", "library", "dead-end start"),
    ("Q08", "admin_entrance", "auditorium", "medium route through lawns"),
    ("Q09", "gate", "b_lab_g", "ground-floor laboratory"),
    ("Q10", "parking_a", "a_lab_g", "parking to laboratory"),
    ("Q11", "cafeteria", "cafeteria", "start equals goal"),
]


def _edge_id(a, b):
    return f"{a}__{b}"


def _detour(index):
    return 1.0 + (index * 7 % 6) * 0.04  # deterministic 1.00 - 1.20


def build_rows():
    positions = {}
    locations = []
    for node_id, name, kind, x, y, floor in NODES:
        z = round(floor * FLOOR_HEIGHT_M, 2)
        positions[node_id] = (x, y, z)
        locations.append({"node_id": node_id, "name": name, "kind": kind,
                          "x": x, "y": y, "z": z, "floor": floor})
    connections = []
    for index, (a, b, ctype, access) in enumerate(EDGES):
        straight = math.dist(positions[a], positions[b])
        factor = 1.0 if ctype == "elevator" else _detour(index)
        distance = math.ceil(straight * factor * 10 + 1e-9) / 10
        connections.append({
            "edge_id": _edge_id(a, b), "source": a, "destination": b,
            "distance_m": f"{distance:.1f}", "stairs": str(ctype == "stairs").lower(),
            "name": f"{dict((n[0], n[1]) for n in NODES)[a]} - {dict((n[0], n[1]) for n in NODES)[b]}",
            "accessibility": access, "connection_type": ctype,
        })
    queries = [{"query_id": q, "start": s, "goal": g, "notes": n} for q, s, g, n in QUERIES]
    return locations, connections, queries


def write_bundle(out=DEFAULT_OUT):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    locations, connections, queries = build_rows()
    for name, rows in (("locations.csv", locations), ("connections.csv", connections),
                       ("test_queries.csv", queries)):
        with (out / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    metadata = {
        "schema_version": 1,
        "campus_id": "synthetic_benchmark",
        "name": "Synthetic benchmark campus - NOT an Air University map",
        "status": "synthetic",
        "notes": ("Invented 37-location layout generated by evaluation/synthetic_campus.py "
                  "for Member 3 benchmarking rehearsals. Never use as campus evidence. "
                  "Replace with Member 2's measured bundle for final results."),
        "coordinate_system": {"type": "local_cartesian", "units": "metres"},
        "csv_coordinates": "local",
        "default_source_ids": ["synthetic_member3"],
        "sources": [{
            "id": "synthetic_member3",
            "citation": "Original synthetic layout authored for evaluation testing; no real campus data.",
            "method": "Designed coordinates; distances = 3D straight line x deterministic 1.00-1.20 detour factor.",
            "collected_on": "2026-12-20",
        }],
    }
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args(argv)
    path = write_bundle(args.out)
    print(f"Wrote synthetic benchmark bundle to {path}")


if __name__ == "__main__":
    main()
