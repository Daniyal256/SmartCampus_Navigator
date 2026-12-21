"""Interactive comparisons of live searches and Member 3's saved E-9 run."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from visualization.graph_2d import COLORS, LABELS
from .benchmark_data import METRICS, RESULTS, load_run
from .planner import ALGORITHMS, search


def live_rows(campus, request):
    rows = []
    for key in ALGORITHMS:
        result = search(campus, key, request)
        rows.append(dict(algorithm=key, found=result.found, path_cost_m=result.distance_m,
                         elapsed_ms=result.elapsed_s * 1000, nodes_expanded=result.nodes_expanded,
                         hops=result.hops, route=" → ".join(result.path)))
    return pd.DataFrame(rows)


def compare(frame, metrics, extra, key):
    frame = frame.sort_values("algorithm", key=lambda names: names.map(
        {name: rank for rank, name in enumerate(ALGORITHMS)}))
    metric = st.selectbox("Chart metric", list(metrics), format_func=metrics.get, key=key)
    measured = frame.dropna(subset=[metric])
    if measured.empty:
        st.info("No values available for this metric. Check route status below.")
    else:
        fig = go.Figure(go.Bar(
            x=measured.algorithm.map(LABELS).tolist(), y=measured[metric].tolist(),
            marker_color=measured.algorithm.map(COLORS).tolist(), width=0.56,
            text=measured[metric].map(lambda n: f"{n:.6g}").tolist(), textposition="outside",
            cliponaxis=False, hovertemplate="%{x} · %{y}<extra></extra>"))
        peak = measured[metric].max()
        fig.update_layout(height=360, margin=dict(t=32, b=56, l=100, r=36),
                          font_color="#142F46", xaxis_automargin=True,
                          plot_bgcolor="white", yaxis_gridcolor="#E3EAF0")
        fig.update_yaxes(title_text=metrics[metric], title_standoff=18, automargin=True,
                         range=[0, peak * 1.18 if peak else 1], tickformat=".4~g",
                         nticks=6, dtick=1 if not peak else None)
        with st.container(width=960):
            st.plotly_chart(fig, theme=None)
    columns = {"algorithm": "Algorithm", **extra, **metrics}
    table = frame[list(columns)].copy()
    table["algorithm"] = table.algorithm.map(LABELS)
    if "found" in table:
        table["found"] = table.found.map({True: "Found", False: "Unreachable"})
    precision = {"time_median_ms": "%.6f", "elapsed_ms": "%.6f", "path_cost_m": "%.3f",
                 "memory_peak_kib": "%.3f"}
    st.dataframe(table.rename(columns=columns), hide_index=True, column_config={
        label: st.column_config.NumberColumn(format=precision[name])
        for name, label in metrics.items() if name in precision})
    st.caption("Blank cells indicate unavailable values. Charts omit missing measurements and retain zeros.")


def live(campus, request):
    st.subheader("Live comparison")
    st.write(f"{campus.nodes[request['start']]['name']} → {campus.nodes[request['goal']]['name']}"
             f" · {st.session_state.policy} · Blocked paths: {', '.join(request['blocked_edges']) or 'none'}")
    st.caption("One search per algorithm on each update. Timings fluctuate and cannot establish "
               "a reliable performance ranking. Memory is not measured here.")
    rows = live_rows(campus, request)
    metrics = {"path_cost_m": "Path cost (m)", "elapsed_ms": "Search time (ms)",
               "nodes_expanded": "Expanded nodes", "hops": "Hops"}
    compare(rows, metrics, {"found": "Route"}, "live_metric")
    st.markdown("**BFS** minimizes hops. **UCS, A* and bidirectional Dijkstra** minimize "
                "weighted distance. **DFS** follows a branch until it finds a route or "
                "must backtrack. It guarantees neither minimum hops nor minimum distance.")
    with st.expander("Route sequences"):
        for row in rows.itertuples():
            st.markdown(f"**{ALGORITHMS[row.algorithm]}**")
            st.write(row.route or "Unreachable")


def benchmarks():
    st.subheader("Saved benchmarks · E-9")
    try:
        info, rows, summary = load_run(RESULTS)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        st.error(f"Cannot read the saved E-9 benchmark files. {error}")
        return
    st.caption(f"Member 3 · {info['generated_utc']} · Python {info['python']} · "
               f"{info['queries']} scenarios · {info['runs']} records · Independent of planner settings")
    with st.expander("Measurement and verification"):
        st.write(info["platform"])
        st.write(f"Dataset: {info['campus_id']} ({info['dataset_status']}). "
                 f"After {info['warmup']} warm-ups, each search ran {info['repeats']} times. "
                 "Time is the median search duration on a prepared graph. Memory is the median "
                 "peak increase in Python allocations over three separate tracemalloc runs. "
                 "Expanded nodes count expansion events.")
        st.write("Member 3 checked reachability and route validity against NetworkX, "
                 "minimum hops for BFS and minimum weighted cost for UCS, A* and "
                 "bidirectional Dijkstra. DFS was checked for a valid path.")
    selected = st.multiselect("Algorithms", list(ALGORITHMS), default=list(ALGORITHMS),
                              format_func=ALGORITHMS.get, key="filters")
    scenario = st.selectbox("Scenario", ["All scenarios", *rows.query_id.unique()], key="scenario")
    if not selected:
        st.info("Select at least one algorithm.")
        return
    if scenario == "All scenarios":
        st.caption("Saved means across scenarios. Cost excludes unreachable and zero-hop routes. "
                   "Time averages the scenario medians. Verification failures are counts.")
        frame = summary[summary.algorithm.isin(selected)].rename(
            columns={"mean_" + key: key for key in METRICS})
        compare(frame, {key: "Mean " + label.lower() for key, label in METRICS.items()},
                {"queries": "Queries", "routes_found": "Found", "verification_failures": "Failures"},
                "saved_metric")
    else:
        frame = rows[(rows.query_id == scenario) & rows.algorithm.isin(selected)]
        row = frame.iloc[0]
        blocked = row.blocked_edges if pd.notna(row.blocked_edges) else "none"
        st.write(f"{row.start} → {row.goal} · Blocked: {blocked} · Avoid stairs: "
                 f"{row.avoid_stairs} · Strict step-free: {row.require_step_free}")
        compare(frame, METRICS, {"found": "Route", "verification": "Verification"}, "saved_metric")

    with st.expander("Original charts and scenario tables · all algorithms"):
        metric = st.session_state.saved_metric
        chart = {"path_cost_m": "path_cost", "nodes_expanded": "expanded_nodes",
                 "time_median_ms": "execution_time", "memory_peak_kib": "memory"}[metric]
        try:
            image = (RESULTS / "charts" / f"{chart}.png").read_bytes()
            if not image.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Invalid chart")
            st.image(image)
            pivot = pd.read_csv(RESULTS / "tables" / f"{metric}_by_query.csv")
            st.dataframe(pivot[["query_id", "category", *ALGORITHMS]], hide_index=True)
        except (OSError, ValueError, KeyError):
            st.warning("The original chart or scenario table is unavailable.")
