"""Small Streamlit messages control a persistent, locally served Three.js map."""
import shutil
import tempfile
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import declare_component

from core.coordinates import node_position
from visualization.route_geometry import load_traces, route_polyline

from .campus_data import E9, locations


PUBLIC = Path(__file__).parent / "viewer" / "public"
MODEL = Path(__file__).resolve().parents[1] / "blender" / "e9_campus.glb"
KEY = "campus_3d"


def world(xyz):
    """Local east, north, up metres -> the existing glTF Y-up frame."""
    east, north, up = xyz
    return [east, up, -north]


def route_payload(campus, result, blocked, flagged, *, avoid_stairs=False):
    traces = load_traces(campus, E9 / "path_points.csv")
    line = route_polyline(campus, traces, result)
    avoided_stairs = {}
    if avoid_stairs:
        marker_nodes = campus.data.get("stair_marker_nodes", {})
        for edge in campus.data["edges"]:
            edge_id = edge["id"]
            if not edge["stairs"] or edge_id in blocked:
                continue
            marker = marker_nodes.get(edge_id) if isinstance(marker_nodes, dict) else None
            avoided_stairs[edge_id] = {
                "trace": [world(point) for point in traces[edge_id]],
                "marker": (world(node_position(campus.nodes[marker]))
                           if marker in (edge["from"], edge["to"]) else None),
            }
    return {
        "algorithm": result.algorithm,
        "found": result.found,
        "start": result.start,
        "goal": result.goal,
        "startPoint": world(node_position(campus.nodes[result.start])),
        "goalPoint": world(node_position(campus.nodes[result.goal])),
        "distance": result.distance_m,
        "edges": list(result.edge_ids),
        "review": sorted(flagged.intersection(result.edge_ids)),
        "route": [world(p) for p in line] if result.hops else [],
        "blocked": {edge: [world(p) for p in traces[edge]] for edge in blocked},
        "avoidedStairs": avoided_stairs,
    }


@st.cache_resource(show_spinner=False)
def _assets(version):
    # Only these public assets belong on the component's HTTP endpoint.
    # Retaining the TemporaryDirectory keeps it alive for the Streamlit process.
    folder = tempfile.TemporaryDirectory(prefix="e9-viewer-")
    for path in (PUBLIC / "index.html", PUBLIC / "viewer.min.js", PUBLIC / "THREE-LICENSE.txt", MODEL):
        shutil.copyfile(path, Path(folder.name) / path.name)
    return folder


def show_campus(campus, result, blocked, flagged, *, avoid_stairs=False):
    try:
        payload = route_payload(campus, result, blocked, flagged, avoid_stairs=avoid_stairs)
        version = tuple(p.stat().st_mtime_ns for p in (MODEL, PUBLIC / "index.html", PUBLIC / "viewer.min.js"))
        component = declare_component("e9_map", path=_assets(version).name)
    except (OSError, KeyError, ValueError) as error:
        st.error(f"3D map unavailable. Choose 2D graph above. {error}")
        return

    def select_label():
        event = st.session_state.get(KEY)
        if (isinstance(event, dict) and event.get("field") in ("start", "goal")
                and event.get("node") in locations(campus)):
            st.session_state[event["field"]] = event["node"]

    component(key=KEY, navigation=payload, version=str(version[0]), modelBytes=MODEL.stat().st_size,
              on_change=select_label)
    st.caption(f"Simulation · {len(flagged)} paths may cross mapped building outlines. "
               "Routes and entrance pins are provisional. Map data © OpenStreetMap contributors.")

