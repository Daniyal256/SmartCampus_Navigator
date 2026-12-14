"""Normalize a campus CSV bundle into the existing validated Campus contract."""

import csv
import json
import math
from pathlib import Path

from .coordinates import geographic_to_local, node_position
from .data_loader import validate
from .errors import DatasetError


def _fail(path, line, field, message):
    raise DatasetError(f"{path}:{line}: {field}: {message}")


def _rows(path, required, allowed):
    """Read comma-separated UTF-8 (including Excel BOM) with physical line errors."""
    path = Path(path)
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            headers = next(reader, None)
            if headers is None:
                _fail(path, 1, "header", "file is empty; a header row is required")
            headers = [cell.strip() for cell in headers]
            if not all(headers) or len(set(headers)) != len(headers):
                _fail(path, 1, "header", "empty or duplicate column names")
            missing, unknown = set(required) - set(headers), set(headers) - set(allowed)
            if missing:
                _fail(path, 1, "header", f"missing columns: {', '.join(sorted(missing))}")
            if unknown:
                _fail(path, 1, "header", f"unknown columns: {', '.join(sorted(unknown))}")
            rows = []
            for values in reader:
                if not values:  # Ignore physical blank lines, not structured empty records.
                    continue
                if len(values) != len(headers):
                    _fail(path, reader.line_num, "row", f"expected {len(headers)} cells, got {len(values)}")
                rows.append((reader.line_num, dict(zip(headers, (cell.strip() for cell in values)))))
            return set(headers), rows
    except (OSError, UnicodeError, csv.Error) as error:
        raise DatasetError(f"{path}: cannot read CSV: {error}") from error


def _required(row, key, path, line):
    value = row.get(key, "")
    if not value:
        _fail(path, line, key, "value is required")
    return value


def _float(row, key, path, line):
    value = _required(row, key, path, line)
    try:
        result = float(value)
    except ValueError:
        _fail(path, line, key, "expected a number")
    if not math.isfinite(result):
        _fail(path, line, key, "expected a finite number")
    return result


def _unique(value, seen, path, line, field):
    if value in seen:
        _fail(path, line, field, f"duplicate {value!r} (first seen at line {seen[value]})")
    seen[value] = line


def _source_refs(row, defaults, known, path, line):
    refs = row.get("source_ids", "")
    refs = [ref.strip() for ref in refs.split(";")] if refs else list(defaults)
    if not refs or any(not ref or ref not in known for ref in refs) or len(set(refs)) != len(refs):
        _fail(path, line, "source_ids", "use distinct known source IDs or metadata default_source_ids")
    return refs


def _pair_id(prefix, a, b, *, undirected=False):
    # Length-prefixing avoids ambiguous IDs when node IDs contain separators.
    if undirected:
        a, b = sorted((a, b))
    return f"{prefix}:{len(a)}:{a}:{len(b)}:{b}"


def _locations(path, mode, origin, defaults, known):
    required = {"node_id", "name"} | ({"x", "y"} if mode == "local" else {"latitude", "longitude"})
    allowed = {"node_id", "name", "kind", "latitude", "longitude", "x", "y", "z",
               "floor", "source_ids", "notes", "building_id"}
    headers, rows = _rows(path, required, allowed)
    if ("latitude" in headers) != ("longitude" in headers):
        _fail(path, 1, "header", "latitude and longitude columns must be supplied together")
    seen, nodes = {}, []
    for line, row in rows:
        node_id = _required(row, "node_id", path, line)
        _unique(node_id, seen, path, line, "node_id")
        node = {"id": node_id, "name": _required(row, "name", path, line),
                "kind": row.get("kind") or "location",
                "source_ids": _source_refs(row, defaults, known, path, line)}
        z = _float(row, "z", path, line) if row.get("z") else 0.0
        if row.get("floor"):
            try:
                node["floor"] = int(row["floor"])
            except ValueError:
                _fail(path, line, "floor", "expected an integer floor number")
            if node["floor"] != 0 and not row.get("z"):
                _fail(path, line, "z", "nonzero floors require an explicit elevation")
        latitude, longitude = row.get("latitude", ""), row.get("longitude", "")
        if mode == "geographic":
            latitude = _required(row, "latitude", path, line)
            longitude = _required(row, "longitude", path, line)
        if bool(latitude) != bool(longitude):
            _fail(path, line, "latitude/longitude", "supply both values or leave both blank")
        if latitude:
            lat = _float(row, "latitude", path, line)
            lon = _float(row, "longitude", path, line)
            if not (-90 < lat < 90 and -180 <= lon <= 180):
                _fail(path, line, "latitude/longitude", "invalid geographic range (polar coordinates unsupported)")
            node.update(latitude=lat, longitude=lon)
        if mode == "geographic":
            if row.get("x") or row.get("y"):
                _fail(path, line, "x/y", "geographic mode derives x/y; leave these cells blank")
            position = geographic_to_local(lat, lon, origin_latitude=origin["latitude"],
                                           origin_longitude=origin["longitude"], elevation_m=z)
            node["position_m"] = list(position[:2])
        else:
            node["position_m"] = [_float(row, "x", path, line), _float(row, "y", path, line)]
        node["elevation_m"] = z
        for key in ("notes", "building_id"):
            if row.get(key):
                node[key] = row[key]
        nodes.append(node)
    return nodes


def _connections(path, nodes, defaults, known):
    _, rows = _rows(path, {"source", "destination", "distance_m", "stairs"},
                     {"edge_id", "source", "destination", "distance_m", "stairs", "name",
                      "accessibility", "source_ids", "notes", "connection_type"})
    by_id = {node["id"]: node for node in nodes}
    seen, pairs, edges = {}, {}, []
    for line, row in rows:
        a, b = (_required(row, key, path, line) for key in ("source", "destination"))
        if a not in by_id or b not in by_id:
            _fail(path, line, "source/destination", "endpoints must exist in this campus's locations.csv")
        if a == b:
            _fail(path, line, "source/destination", "self-loops are not supported")
        pair = tuple(sorted((a, b)))
        _unique(pair, pairs, path, line, "source/destination (undirected)")
        edge_id = row.get("edge_id") or _pair_id("edge", a, b, undirected=True)
        _unique(edge_id, seen, path, line, "edge_id")
        distance = _float(row, "distance_m", path, line)
        if distance <= 0:
            _fail(path, line, "distance_m", "distance must be positive")
        if distance + 1e-9 < math.dist(node_position(by_id[a]), node_position(by_id[b])):
            _fail(path, line, "distance_m", "below 3D straight-line distance; A* heuristic would be unsafe")
        boolean = _required(row, "stairs", path, line).lower()
        if boolean not in ("true", "false", "1", "0", "yes", "no"):
            _fail(path, line, "stairs", "expected true/false, 1/0 or yes/no")
        stairs = boolean in ("true", "1", "yes")
        accessibility = row.get("accessibility") or "unknown"
        if accessibility not in ("unknown", "verified_step_free", "not_step_free"):
            _fail(path, line, "accessibility", "invalid accessibility status")
        if stairs and accessibility == "verified_step_free":
            _fail(path, line, "accessibility", "stairs cannot be verified step-free")
        edge = {"id": edge_id, "name": row.get("name") or f"{by_id[a]['name']} to {by_id[b]['name']}",
                "from": a, "to": b, "distance_m": distance, "stairs": stairs,
                "accessibility": accessibility,
                "source_ids": _source_refs(row, defaults, known, path, line)}
        if row.get("notes"):
            edge["notes"] = row["notes"]
        if row.get("connection_type"):
            kind = row["connection_type"]
            if kind not in ("walkway", "stairs", "ramp", "elevator") or stairs != (kind == "stairs"):
                _fail(path, line, "connection_type", "use walkway/stairs/ramp/elevator consistent with the stairs flag")
            edge["connection_type"] = kind
        edges.append(edge)
    return edges


def load_test_queries_csv(path, node_ids):
    """Load fixed query pairs independently for Member 3, with endpoint checks."""
    path = Path(path)
    headers, rows = _rows(path, {"start"}, {"query_id", "start", "goal", "destination", "notes"})
    endpoints = headers & {"goal", "destination"}
    if len(endpoints) != 1:
        _fail(path, 1, "header", "supply exactly one of goal or destination")
    endpoint = next(iter(endpoints))
    known, seen, queries = set(node_ids), {}, []
    for line, row in rows:
        start, goal = (_required(row, key, path, line) for key in ("start", endpoint))
        if start not in known or goal not in known:
            _fail(path, line, "start/goal", "query endpoints must exist in this campus")
        query_id = row.get("query_id") or _pair_id("query", start, goal)
        _unique(query_id, seen, path, line, "query_id")
        query = {"id": query_id, "start": start, "goal": goal}
        if row.get("notes"):
            query["notes"] = row["notes"]
        queries.append(query)
    return queries


def load_csv_campus(directory):
    """Load metadata.json + locations.csv + connections.csv + test_queries.csv.

    Metadata contains campus identity, sources, optional default_source_ids and
    csv_coordinates ('local' or 'geographic'). Geographic input requires origin.
    Optional building/scenery data stays in metadata, preserving the UI contract.
    """
    directory = Path(directory)
    metadata_path = directory / "metadata.json"
    try:
        with metadata_path.open(encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or any(key in data for key in ("nodes", "edges", "queries")):
            raise DatasetError("metadata must be an object without nodes, edges or queries arrays")
        data.update(nodes=[], edges=[], queries=[])
        data.setdefault("buildings", [])
        data.setdefault("coordinate_system", {"type": "local_cartesian", "units": "metres"})
        validate(data)
        mode = data.get("csv_coordinates", "local")
        if mode not in ("local", "geographic"):
            raise DatasetError("csv_coordinates must be local or geographic")
        origin = data.get("origin")
        if origin is not None:
            if not isinstance(origin, dict) or not {"latitude", "longitude"} <= set(origin):
                raise DatasetError("origin requires numeric latitude and longitude")
            geographic_to_local(origin["latitude"], origin["longitude"],
                                origin_latitude=origin["latitude"], origin_longitude=origin["longitude"])
        if mode == "geographic" and origin is None:
            raise DatasetError("geographic CSV input requires origin latitude and longitude")
        defaults = data.get("default_source_ids", [])
        known = {source["id"] for source in data["sources"]}
        if (not isinstance(defaults, list) or any(not isinstance(ref, str) or ref not in known for ref in defaults)
                or len(set(defaults)) != len(defaults)):
            raise DatasetError("default_source_ids must be distinct known source IDs")
    except (OSError, ValueError) as error:
        raise DatasetError(f"{metadata_path}: {error}") from error
    data["nodes"] = _locations(directory / "locations.csv", mode, origin, defaults, known)
    data["edges"] = _connections(directory / "connections.csv", data["nodes"], defaults, known)
    data["queries"] = load_test_queries_csv(directory / "test_queries.csv", (n["id"] for n in data["nodes"]))
    return validate(data)
