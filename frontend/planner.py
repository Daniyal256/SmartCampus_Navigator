import streamlit as st
from core.agent import NavigationAgent

from .campus_data import locations


ALGORITHMS = {
    "astar": "A* Search",
    "bfs": "Breadth-first search (BFS)",
    "dfs": "Depth-first search (DFS)",
    "ucs": "Uniform-cost search (UCS)",
    "bidirectional": "Weighted bidirectional Dijkstra",
}


def reopen_all():
    st.session_state.blocked = []


def search(campus, algorithm, request):
    return NavigationAgent(campus).plan(algorithm=algorithm, **request)


def controls(campus, compare):
    with st.sidebar:
        junctions = st.toggle("Include junctions", key="junctions")
        options = locations(campus, junctions)

        def label(key):
            return f"{campus.nodes[key]['name']} · {key}"

        for key, default in (("start", "N01"), ("goal", "N03")):
            if st.session_state.get(key) not in options:
                st.session_state[key] = default if default in options else options[0]

        start = st.selectbox("Start", options, key="start", format_func=label)
        goal = st.selectbox("Destination", options, key="goal", format_func=label)
        algorithm = st.selectbox("Algorithm", list(ALGORITHMS), key="algorithm",
                                 format_func=ALGORITHMS.get, disabled=compare)
        policy = st.radio("Routing policy", ["Standard", "Avoid stairs", "Strict step-free"],
                          key="policy")
        if policy == "Avoid stairs":
            st.caption("No stairs are marked in this draft. This filter cannot confirm access.")
        elif policy == "Strict step-free":
            st.caption("Only verified step-free connections qualify. None are verified yet.")
        paths = {edge["id"]: f"{edge['id']} · {edge['name']}" for edge in campus.data["edges"]}
        # The multi-select shrinks on blur. Keep the action above it so a click
        # cannot miss the button when several closures are selected.
        with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
            st.write("Blocked paths")
            if st.session_state.get("blocked"):
                st.button("Reopen all paths", on_click=reopen_all, type="tertiary")
        blocked = st.multiselect("Blocked paths", list(paths), format_func=paths.get,
                                 key="blocked", placeholder="Search by path ID or name",
                                 label_visibility="collapsed")
        st.caption("The route updates automatically when you change a selection.")

    return algorithm, dict(
        start=start, goal=goal, blocked_edges=tuple(blocked),
        avoid_stairs=policy == "Avoid stairs", require_step_free=policy == "Strict step-free",
    )


def summary(result):
    if not result.found:
        if st.session_state.policy == "Strict step-free":
            st.warning("No verified step-free route is available. Field verification is pending.")
        else:
            st.warning("No route is available. Reopen a path or change the route settings.")
        return
    if not result.hops:
        st.info("You are already at the destination.")
    distance, time, nodes, hops = st.columns(4)
    distance.metric("Distance", f"{result.distance_m:.3f} m")
    time.metric("Search time", f"{result.elapsed_s * 1000:.4f} ms",
                help="One search including route reconstruction, excluding rendering.")
    nodes.metric("Expanded nodes", result.nodes_expanded, help="Counts expansion events.")
    hops.metric("Hops", result.hops)


def details(campus, result, flagged):
    if not result.found:
        return
    review = sorted(flagged.intersection(result.edge_ids))
    if review:
        st.warning("Possible building overlap on " + ", ".join(review) + ".")
    with st.expander("Route details"):
        edges = {edge["id"]: edge for edge in campus.data["edges"]}
        for index, node in enumerate(result.path):
            line = f"{index + 1}. **{campus.nodes[node]['name']}** · {node}"
            if index:
                edge = edges[result.edge_ids[index - 1]]
                line += f" · via {edge['id']} · {edge['distance_m']:.3f} m"
            st.markdown(line)
