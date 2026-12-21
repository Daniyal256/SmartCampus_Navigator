"""Run python -m scripts.trace_diagnostic to inspect the draft E-9 overlay."""

from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from core.coordinates import node_position
from frontend.campus_data import E9, load_e9
from visualization.route_geometry import load_traces


def main():
    campus, flagged = load_e9()
    traces = load_traces(campus, E9 / "path_points.csv")
    fig = Figure(figsize=(15, 11), facecolor="white")
    ax = fig.subplots()
    navy, teal, red = "#142F46", "#006B69", "#C74229"
    for building in campus.data["buildings"]:
        x, y = zip(*building["footprint_m"])
        ax.fill(x, y, color="#DCE5EC", ec="#8197A8")
        ax.text(sum(x)/len(x), sum(y)/len(y), building["id"], color="#47627A",
                ha="center", weight="bold", fontsize=9)
    for key, points in traces.items():
        x, y, _ = zip(*points)
        ax.plot(x, y, color=red if key in flagged else teal, lw=2)
        if key in flagged:
            i = len(x) // 2
            shift = {"E46": (0, -13), "E38": (5, 0), "E18": (6, -2),
                     "E36": (-8, -10)}.get(key, (0, 0))
            ax.annotate(key, ((x[i-1]+x[i])/2, (y[i-1]+y[i])/2), color=red,
                    xytext=shift, textcoords="offset points",
                    fontsize=8, bbox=dict(fc="white", ec="none", pad=1))
    for key, node in campus.nodes.items():
        x, y, _ = node_position(node)
        destination = node["kind"] == "destination"
        ax.scatter(x, y, color=navy, marker="o" if destination else "D", s=30 if destination else 14,
                   edgecolors="white", linewidths=0.5, zorder=4)
        offset = (-22, 5) if key in {"N07", "N12", "N16", "N19", "N11", "N14"} else (3, 4)
        ax.annotate(key, (x, y), xytext=offset, textcoords="offset points", fontsize=8, color=navy)
    ax.set_aspect("equal")
    ax.set_xlabel("East from N01 (m)")
    ax.set_ylabel("North from N01 (m)")
    ax.set_axisbelow(True)
    ax.grid(color="#EDF1F5")
    fig.text(.12, .955, "E-9   /   Walking traces and building outlines", color=navy,
             fontsize=20, weight="bold")
    fig.text(.12, .925, f"Simulation   ·   {sum(map(len, traces.values()))} points   ·   "
             f"{len(traces)} candidate paths   ·   {len(flagged)} flagged for outline review   ·   "
             "Routes and accessibility unverified", color=navy)
    ax.legend(handles=[Line2D([], [], color=teal, label="Draft trace"),
                       Line2D([], [], color=red, label="Review entire edge"),
                       Line2D([], [], color=navy, marker="o", ls="", label="Destination"),
                       Line2D([], [], color=navy, marker="D", ls="", label="Junction")],
              loc="lower right", frameon=False)
    fig.text(.12, .035, "Air University draft walking network   ·   Outlines © OpenStreetMap contributors "
             "(ODbL)   ·   openstreetmap.org/copyright   ·   No independent model anchors", fontsize=9)
    output = Path(__file__).resolve().parents[1] / "docs" / "e9-traces.png"
    fig.savefig(output, dpi=160)
    print(output)


if __name__ == "__main__":
    main()
