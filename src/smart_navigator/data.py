"""Load and validate independent campus graphs without third-party packages."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class DatasetError(ValueError):
    """A dataset violates the documented campus format."""


@dataclass(frozen=True)
class Campus:
    data: dict[str, Any]

    @property
    def nodes(self) -> dict[str, dict[str, Any]]:
        return {node["id"]: node for node in self.data["nodes"]}

    def adjacency(self, blocked_edges=(), avoid_stairs=False):
        """Return an undirected graph; preserve the original dataset.

        Entries are (neighbor_id, distance_m, edge_id). Avoiding stairs does
        not certify wheelchair accessibility.
        """
        blocked = set(blocked_edges)
        known = {edge["id"] for edge in self.data["edges"]}
        if blocked - known:
            raise DatasetError(f"Unknown blocked edges: {sorted(blocked - known)}")
        graph = {node_id: [] for node_id in self.nodes}
        for edge in self.data["edges"]:
            if edge["id"] in blocked or (avoid_stairs and edge["stairs"]):
                continue
            a, b, distance = edge["from"], edge["to"], edge["distance_m"]
            graph[a].append((b, distance, edge["id"]))
            graph[b].append((a, distance, edge["id"]))
        return graph

    def connected_components(self):
        graph = self.adjacency()
        remaining = set(graph)
        components = []
        while remaining:
            seen = set()
            pending = [min(remaining)]
            while pending:
                current = pending.pop()
                if current in seen:
                    continue
                seen.add(current)
                pending.extend(neighbor for neighbor, _, _ in graph[current])
            remaining -= seen
            components.append(sorted(seen))
        return components

    def readiness_issues(self):
        """Assignment readiness is separate from structural validity."""
        issues = []
        if len(self.data["nodes"]) < 25:
            issues.append("Needs at least 25 locations")
        if len(self.data["edges"]) < 40:
            issues.append("Needs at least 40 unique undirected connections")
        if len(self.data["queries"]) < 10:
            issues.append("Needs at least 10 benchmark queries")
        if len(self.connected_components()) != 1:
            issues.append("Walking graph must be nonempty and connected")
        if self.data["status"] != "collected":
            issues.append("Dataset is a template or synthetic example")
        return issues


def _require(condition, message):
    if not condition:
        raise DatasetError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _point(value):
    return isinstance(value, list) and len(value) == 2 and all(_number(v) for v in value)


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
        straight = math.dist(by_id[a]["position_m"], by_id[b]["position_m"])
        _require(distance + 1e-9 >= straight,
                 f"{edge['id']}: distance below straight-line distance; A* heuristic would be unsafe")
        _require(type(edge.get("stairs")) is bool, f"{edge['id']}: stairs must be true/false")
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
        provenance(building)

    for query in _records(data, "queries"):
        _require(isinstance(query.get("start"), str) and query["start"] in by_id
                 and isinstance(query.get("goal"), str) and query["goal"] in by_id,
                 f"{query['id']}: query endpoints must belong to this campus")
    return Campus(data)


def load_campus(path):
    try:
        with Path(path).open(encoding="utf-8") as handle:
            return validate(json.load(handle))
    except (OSError, ValueError) as error:
        raise DatasetError(f"{path}: {error}") from error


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
