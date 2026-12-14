"""Campus JSON/CSV validation and loading; no plotting dependencies."""

import json
import math
from pathlib import Path
from .graph import Campus
from .errors import DatasetError
from .coordinates import geographic_to_local, node_position
from .alignment import ModelAlignment

def _require(condition, message):
    if not condition:
        raise DatasetError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _point(value):
    return isinstance(value, list) and len(value) == 2 and all(_number(v) for v in value)


def _color(value):
    return (isinstance(value, str) and len(value) == 7 and value[0] == "#"
            and all(c.lower() in "0123456789abcdef" for c in value[1:]))


def _records(data, key):
    rows = data.get(key)
    _require(isinstance(rows, list), f"{key}: expected a list")
    ids = set()
    for row in rows:
        _require(isinstance(row, dict) and _text(row.get("id")), f"{key}: each record needs an id")
        _require(row["id"] not in ids, f"{key}: duplicate id {row['id']}")
        ids.add(row["id"])
    return rows


def validate(data):
    _require(isinstance(data, dict), "Dataset must be an object")
    _require(type(data.get("schema_version")) is int and data["schema_version"] == 1,
             "schema_version must be 1")
    for key in ("campus_id", "name", "notes"):
        _require(_text(data.get(key)), f"{key}: expected nonempty text")
    _require(data.get("status") in ("template", "synthetic", "collected"), "Invalid status")
    _require(data.get("coordinate_system") == {"type": "local_cartesian", "units": "metres"},
             "Use local_cartesian coordinates in metres")
    origin = data.get("origin")
    if origin is not None:
        _require(isinstance(origin, dict) and {"latitude", "longitude"} <= set(origin),
                 "origin requires numeric latitude and longitude")
        try:
            geographic_to_local(origin["latitude"], origin["longitude"],
                                origin_latitude=origin["latitude"], origin_longitude=origin["longitude"])
        except ValueError as error:
            raise DatasetError(f"Invalid origin: {error}") from error
    if "model_alignment" in data:
        ModelAlignment.from_metadata(data["model_alignment"])
    sources = _records(data, "sources")
    source_ids = {s["id"] for s in sources}
    for source in sources:
        for key in ("citation", "method", "collected_on"):
            _require(_text(source.get(key)), f"Source {source['id']} needs {key}")

    def provenance(row):
        refs = row.get("source_ids")
        _require(isinstance(refs, list) and bool(refs)
                 and all(isinstance(ref, str) and ref in source_ids for ref in refs),
                 f"{row['id']}: source_ids must reference known sources")

    nodes = _records(data, "nodes")
    by_id = {n["id"]: n for n in nodes}
    for node in nodes:
        _require(_text(node.get("name")) and _text(node.get("kind")), f"{node['id']}: name/kind required")
        _require(_point(node.get("position_m")), f"{node['id']}: position_m needs finite [x, y]")
        _require(_number(node.get("elevation_m", 0)), f"{node['id']}: elevation_m must be finite")
        if "floor" in node:
            _require(type(node["floor"]) is int, f"{node['id']}: floor must be an integer")
        provenance(node)

    pairs = set()
    for edge in _records(data, "edges"):
        a, b = edge.get("from"), edge.get("to")
        _require(isinstance(a, str) and isinstance(b, str) and a in by_id and b in by_id,
                 f"{edge['id']}: endpoints must belong to this campus")
        _require(a != b, f"{edge['id']}: self-loops are not supported")
        pair = tuple(sorted((a, b)))
        _require(pair not in pairs, f"{edge['id']}: duplicate undirected connection")
        pairs.add(pair)
        distance = edge.get("distance_m")
        _require(_number(distance) and distance > 0, f"{edge['id']}: distance must be positive and finite")
        straight = math.dist(node_position(by_id[a]), node_position(by_id[b]))
        _require(distance + 1e-9 >= straight,
                 f"{edge['id']}: distance below straight-line distance; A* heuristic would be unsafe")
        _require(type(edge.get("stairs")) is bool, f"{edge['id']}: stairs must be true/false")
        if "connection_type" in edge:
            _require(edge["connection_type"] in ("walkway", "stairs", "ramp", "elevator"),
                     f"{edge['id']}: invalid connection_type")
            _require(edge["stairs"] == (edge["connection_type"] == "stairs"),
                     f"{edge['id']}: connection_type and stairs flag conflict")
        _require(edge.get("accessibility") in ("unknown", "verified_step_free", "not_step_free"),
                 f"{edge['id']}: invalid accessibility status")
        _require(not (edge["stairs"] and edge["accessibility"] == "verified_step_free"),
                 f"{edge['id']}: stairs cannot be verified step-free")
        _require(_text(edge.get("name")), f"{edge['id']}: name required")
        provenance(edge)

    for building in _records(data, "buildings"):
        footprint = building.get("footprint_m")
        _require(isinstance(footprint, list) and len(footprint) >= 3 and all(_point(p) for p in footprint),
                 f"{building['id']}: footprint needs at least three [x, y] points")
        area = abs(sum(p[0] * q[1] - q[0] * p[1]
                       for p, q in zip(footprint, footprint[1:] + footprint[:1])))
        _require(area > 0, f"{building['id']}: footprint has zero area")
        _require(_text(building.get("name")), f"{building['id']}: name required")
        _require(_number(building.get("height_m")) and building["height_m"] > 0,
                 f"{building['id']}: height must be positive and finite")
        for key in ("color", "roof_color"):
            if key in building:
                _require(_color(building[key]), f"{building['id']}: {key} must be #RRGGBB")
        provenance(building)

    for query in _records(data, "queries"):
        _require(isinstance(query.get("start"), str) and query["start"] in by_id
                 and isinstance(query.get("goal"), str) and query["goal"] in by_id,
                 f"{query['id']}: query endpoints must belong to this campus")
    if "scenery" in data:
        scenery = data["scenery"]
        _require(isinstance(scenery, dict), "scenery must be an object")
        for surface in _records(scenery, "surfaces"):
            points = surface.get("footprint_m")
            _require(surface.get("kind") in ("road", "parking", "soil", "garden", "paving"),
                     f"{surface['id']}: invalid surface kind")
            _require(isinstance(points, list) and len(points) == 4 and all(_point(p) for p in points),
                     f"{surface['id']}: scenery surface needs four finite corners")
            turns = [(b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])
                     for a,b,c in zip(points, points[1:]+points[:1], points[2:]+points[:2])]
            _require(all(t > 0 for t in turns) or all(t < 0 for t in turns),
                     f"{surface['id']}: surface corners must form a convex quadrilateral")
            provenance(surface)
        for key in ("trees", "cars"):
            for item in _records(scenery, key):
                _require(_point(item.get("position_m")), f"{item['id']}: position_m needs finite [x, y]")
                if key == "cars":
                    color = item.get("color")
                    _require(_color(color),
                             f"{item['id']}: color must be #RRGGBB")
                provenance(item)
    return Campus(data)


def load_campus(path):
    """Load a JSON file or a directory containing a campus CSV bundle."""
    if Path(path).is_dir():
        return load_csv_campus(path)
    try:
        with Path(path).open(encoding="utf-8") as handle:
            return validate(json.load(handle))
    except (OSError, ValueError) as error:
        raise DatasetError(f"{path}: {error}") from error


def load_csv_campus(directory):
    """Explicit CSV-bundle entry point; same Campus result as JSON loading."""
    from .csv_loader import load_csv_campus as load
    return load(directory)


def load_catalog(path):
    """Load each campus independently; never merge their local coordinates."""
    path = Path(path)
    try:
        catalog = json.loads(path.read_text(encoding="utf-8"))
        _require(isinstance(catalog, dict) and catalog.get("schema_version") == 1,
                 "Invalid catalog version")
        entries = _records(catalog, "campuses")
        campuses = {}
        for entry in entries:
            _require(_text(entry.get("file")), "Catalog entry needs file")
            campus = load_campus(path.parent / entry["file"])
            _require(campus.data["campus_id"] == entry["id"], "Catalog/campus id mismatch")
            campuses[entry["id"]] = campus
        return campuses
    except (OSError, ValueError) as error:
        raise DatasetError(f"{path}: {error}") from error
