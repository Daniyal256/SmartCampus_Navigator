"""Local metre polylines (east, north, up) for the planar E-9 traces."""

import csv
import math
from pathlib import Path

from core.coordinates import node_position
from core.result import SearchResult


def load_traces(campus, path):
    """Validate complete, zero-indexed source-to-destination traces by edge ID."""
    edges = {edge["id"]: edge for edge in campus.data["edges"]}
    groups = {key: {} for key in edges}
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        if reader.fieldnames != ["edge_id", "sequence", "x_m", "y_m"]:
            raise ValueError("Expected edge_id,sequence,x_m,y_m in walking traces")
        for row in reader:
            key = row["edge_id"]
            if key not in groups or None in row:
                raise ValueError(f"Unknown edge or extra fields at line {reader.line_num}: {key}")
            try:
                index = int(row["sequence"])
                point = (float(row["x_m"]), float(row["y_m"]), 0.0)
            except (TypeError, ValueError) as error:
                raise ValueError(f"{key}: invalid trace at line {reader.line_num}") from error
            if index in groups[key] or not all(map(math.isfinite, point)):
                raise ValueError(f"{key}: duplicate sequence or non-finite coordinate")
            groups[key][index] = point

    traces = {}
    for key, group in groups.items():
        if len(group) < 2 or set(group) != set(range(len(group))):
            raise ValueError(f"{key}: missing points or non-contiguous sequence")
        points = tuple(group[i] for i in range(len(group)))
        edge = edges[key]
        for index, field in ((0, "from"), (-1, "to")):
            if points[index] != node_position(campus.nodes[edge[field]]):
                raise ValueError(f"{key}: {field} endpoint disagrees with local node position")
        traces[key] = points
    return traces


def route_polyline(campus, traces, result: SearchResult):
    """Follow the filtered search result without changing its path or cost."""
    if not result.found:
        return ()
    if not result.path or len(result.path) != len(result.edge_ids) + 1:
        raise ValueError("Inconsistent route nodes and edge IDs")
    line = [node_position(campus.nodes[result.path[0]])]
    for key, target in zip(result.edge_ids, result.path[1:]):
        points = traces.get(key)
        if not points or len(points) < 2:
            raise ValueError(f"{key}: missing walking geometry")
        if points[-1] == line[-1]:
            points = points[::-1]
        if points[0] != line[-1] or points[-1] != node_position(campus.nodes[target]):
            raise ValueError(f"{key}: trace does not connect route nodes")
        line.extend(points[1:])
    return tuple(line)
