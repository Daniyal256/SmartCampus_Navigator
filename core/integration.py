"""Member 1 handoff adapter: one plan, detached geometry and evaluation context.

No plotting, benchmark runner, memory tracing or frontend imports are required.
The original NavigationAgent/SearchResult API stays unchanged.
"""

import json

from .accessibility import normalize_blocked_edges
from .agent import NavigationAgent
from .alignment import ModelAlignment
from .coordinates import node_position


def plan_route(campus, start, goal, *, algorithm="astar", blocked_edges=(),
               avoid_stairs=False, require_step_free=False):
    """Return a JSON-ready envelope derived from one canonical planning call.

    Closures are snapshotted before planning so generators cannot disappear from
    the exported context. Geometry is copied and keeps the actual node elevations.
    Optional model transforms affect geometry only, never distances or timings.
    Evaluation memory remains None: Member 3 must measure it separately.
    """
    blocked = normalize_blocked_edges(blocked_edges)
    result = NavigationAgent(campus).plan(
        start, goal, algorithm=algorithm, blocked_edges=blocked,
        avoid_stairs=avoid_stairs, require_step_free=require_step_free,
    )
    nodes = campus.nodes
    edges = {edge["id"]: edge for edge in campus.data["edges"]}
    metadata = campus.data.get("model_alignment")
    transform = ModelAlignment.from_metadata(metadata) if metadata is not None else None

    def local(node_id):
        return list(node_position(nodes[node_id]))

    def model(node_id):
        return list(transform.to_model(node_position(nodes[node_id])))

    segments = []
    for a, b, edge_id in zip(result.path, result.path[1:], result.edge_ids):
        edge = edges[edge_id]
        segments.append({
            "edge_id": edge_id, "from": a, "to": b,
            "distance_m": edge["distance_m"], "stairs": edge["stairs"],
            "accessibility": edge["accessibility"],
            "connection_type": edge.get("connection_type", "stairs" if edge["stairs"] else "walkway"),
            "local_coordinates": [local(a), local(b)],
            "model_coordinates": [model(a), model(b)] if transform else None,
        })
    request = {
        "start": start, "goal": goal, "algorithm": algorithm,
        "blocked_edges": sorted(blocked), "avoid_stairs": avoid_stairs,
        "require_step_free": require_step_free,
    }
    evaluation = {
        "campus_id": campus.data["campus_id"], "dataset_status": campus.data["status"],
        "start": start, "goal": goal, "algorithm": algorithm,
        "blocked_edges_json": json.dumps(sorted(blocked), ensure_ascii=False, separators=(",", ":")),
        "avoid_stairs": avoid_stairs, "require_step_free": require_step_free,
        "found": result.found, "path_cost_m": result.distance_m, "hops": result.hops,
        "nodes_expanded": result.nodes_expanded, "search_elapsed_s": result.elapsed_s,
        "timing_scope": "search_and_reconstruction", "memory_peak_bytes": None,
        "path_node_ids_json": json.dumps(list(result.path), ensure_ascii=False, separators=(",", ":")),
    }
    return {
        "schema_version": 1, "campus_id": campus.data["campus_id"],
        "dataset_status": campus.data["status"], "request": request,
        "result": result.to_dict(),
        "route": {
            "node_ids": list(result.path), "labels": [nodes[key]["name"] for key in result.path],
            "local_coordinates": [local(key) for key in result.path],
            "model_coordinates": [model(key) for key in result.path] if transform else None,
            "local_coordinate_units": "metres",
            "model_alignment_applied": transform is not None,
            "model_transform": {"scale": transform.scale, "rotation_deg": transform.rotation_deg,
                                "translation": list(transform.translation)} if transform else None,
            "segments": segments,
        },
        "evaluation": evaluation,
    }
