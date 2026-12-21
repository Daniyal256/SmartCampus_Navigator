"""Run with python -m streamlit run app.py from the repository root."""

import csv

import streamlit as st

from frontend.campus_data import load_e9
from frontend.map_view import campus_figure
from frontend.planner import details, plan, summary


st.set_page_config(page_title="E-9 Navigator | Air University", layout="wide")
st.caption("AIR UNIVERSITY   /   ISLAMABAD   /   E-9")
st.title("Campus Navigator", anchor=False)
st.markdown("**Simulation only**  ·  Walking routes and accessibility await field verification.")

try:
    campus, flagged = load_e9()
except (ValueError, OSError, csv.Error, KeyError) as error:
    st.error(f"Cannot load the E-9 campus data. Check the CSV bundle. {error}")
    st.stop()

with st.sidebar:
    st.header("Plan a route", anchor=False)
    st.caption(f"{len(campus.nodes)} locations · {len(campus.data['edges'])} candidate paths")

try:
    result = plan(campus)
except ValueError as error:
    st.error(f"Cannot plan this route. {error}")
    st.stop()

summary(result)
heading, settings = st.columns([3, 1])
heading.subheader(f"{campus.nodes[result.start]['name']} → {campus.nodes[result.goal]['name']}",
                  anchor=False)
distances = settings.toggle("Edge lengths (m)", key="distances")
st.caption("S = start   ·   G = goal   ·   Red × = blocked   ·   "
           "Grey lines show candidate connections, including those excluded by policy. "
           "This diagram omits path bends.")
figure = campus_figure(campus, result, st.session_state.blocked, distances)
st.pyplot(figure, clear_figure=True)
details(campus, result, flagged)

with st.expander("About the E-9 data"):
    st.write(f"Dataset status: {campus.data['status']}. "
             f"{len(flagged)} paths may cross building outlines. "
             "Entrance pins are provisional. Stair flags are placeholders and "
             "all connections have unknown accessibility.")
    st.caption("Source: Air University E-9 draft walking network · data/campuses/e9")
