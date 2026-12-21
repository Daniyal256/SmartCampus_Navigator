"""Run with python -m streamlit run app.py from the repository root."""

import csv

import streamlit as st

from frontend.campus_data import load_e9
from frontend.map_view import campus_figure
from frontend.planner import details, controls, search, summary


st.set_page_config(page_title="E-9 Navigator | Air University", layout="wide")
st.html("""<style>
.stMainBlockContainer {padding-top: 3.6rem; max-width: 1580px}
.stMainBlockContainer h1 {font-size: 2rem; padding: 0 0 .35rem}
.stMainBlockContainer h3 {font-size: 1.25rem}
.stMainBlockContainer [data-testid="stVerticalBlock"] {gap: .55rem}
[data-testid="stMetricValue"] {font-size: 1.55rem}
</style>""")
st.caption("AIR UNIVERSITY   /   ISLAMABAD   /   E-9")
st.title("Campus Navigator", anchor=False)
st.markdown("**Simulation only**  ·  Walking routes and accessibility await field verification.")

try:
    campus, flagged = load_e9()
except (ValueError, OSError, csv.Error, KeyError) as error:
    st.error(f"Cannot load the E-9 campus data. Check the CSV bundle. {error}")
    st.stop()

view = st.segmented_control("View", ["Route planner", "Live comparison", "Saved benchmarks"],
                            default="Route planner", key="view", label_visibility="collapsed")
if view != "Route planner":
    for key in ("map_mode", "distances"):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
if view == "Saved benchmarks":
    from frontend.comparison import benchmarks
    # Retain planner widgets while the independent benchmark view is active.
    for key in ("junctions", "start", "goal", "algorithm", "policy", "blocked"):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    benchmarks()
    st.stop()

with st.sidebar:
    st.header("Plan a route", anchor=False)
    st.caption(f"{len(campus.nodes)} locations · {len(campus.data['edges'])} candidate paths")

try:
    algorithm, request = controls(campus, view == "Live comparison")
    if view == "Live comparison":
        from frontend.comparison import live
        live(campus, request)
        st.stop()
    result = search(campus, algorithm, request)
except ValueError as error:
    st.error(f"Cannot plan this route. {error}")
    st.stop()

summary(result)
heading, settings = st.columns([2, 1], vertical_alignment="center")
heading.subheader(f"{campus.nodes[result.start]['name']} → {campus.nodes[result.goal]['name']}",
                  anchor=False)
mode = settings.segmented_control("Map", ["3D campus", "2D graph"], default="3D campus",
                                  key="map_mode", label_visibility="collapsed")
if mode == "2D graph":
    distances = st.toggle("Edge lengths (m)", key="distances")
    st.caption("S = start   ·   G = goal   ·   Red × = blocked   ·   "
               "Grey lines show candidate connections, including those excluded by policy. "
               "This diagram omits path bends.")
    figure = campus_figure(campus, result, st.session_state.blocked, distances)
    st.pyplot(figure, clear_figure=True)
else:
    from frontend.viewer_3d import show_campus
    show_campus(campus, result, request["blocked_edges"], flagged)
details(campus, result, flagged)

with st.expander("About the E-9 data"):
    st.write(f"Dataset status: {campus.data['status']}. "
             f"{len(flagged)} paths may cross building outlines. "
             "Entrance pins are provisional. Stair flags are placeholders and "
             "all connections have unknown accessibility.")
    st.caption("Source: Air University E-9 draft walking network · data/campuses/e9")
