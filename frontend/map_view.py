"""Presentation adjustments for the team's NetworkX graph."""

from matplotlib.figure import Figure

from visualization.graph_2d import draw_route


def campus_figure(campus, result, blocked, distances=False):
    # A standalone Figure avoids shared pyplot state between Streamlit sessions.
    fig = Figure(figsize=(12, 8.5))
    ax = fig.subplots()
    draw_route(campus, result if result.found else None, blocked_edges=blocked, ax=ax,
               show_node_labels=False, show_edge_labels=distances)
    # The app already displays the simulation notice, metrics and map key.
    ax.set_title("", loc="left")
    ax.get_legend().remove()
    for text in list(ax.texts):
        if text.get_text().startswith(campus.data["name"]):
            text.remove()
        elif result.found and result.start == result.goal and text.get_text() == "S":
            text.set_text("S/G")
            text.set_fontsize(7)

    # Keep long junction names off the map unless selected as an endpoint.
    for key, node in campus.nodes.items():
        if node["kind"] != "destination" and key not in (result.start, result.goal):
            continue
        above = key not in {"N03", "N11", "N14", "N17", "N19", "N25"}
        offset = 12 if key in (result.start, result.goal) else 6
        if key == "N03":
            offset += 10  # Clear the angled link to the auditorium.
        ax.annotate(node["name"], node["position_m"][:2], ha="center",
                    va="bottom" if above else "top", fontsize=9, color="#142F46",
                    xytext=(0, offset if above else -offset), textcoords="offset points",
                    zorder=8, bbox=dict(fc="white", ec="none", alpha=0.85, pad=1))
    ax.margins(x=0.085, y=0.09)
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    return fig
