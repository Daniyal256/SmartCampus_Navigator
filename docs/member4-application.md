# E-9 route planner

Run `python -m streamlit run app.py` from the repository root with the UI extra installed.

## How the planner works

The sidebar stores node IDs, algorithm, policy and closures in Streamlit
widget state. Each rerun loads the small E-9 CSV bundle and calls
`NavigationAgent.plan` once. Its immutable `SearchResult` feeds the metrics,
ordered steps and Member 3's `draw_route` directly. No prior result is stored.
Changing display options also runs a new search, so single-run times vary.
The time covers search and reconstruction. Expansion counts are events.

Closures filter both directions for this request. Remove individual selections
or use Reopen all paths. A* and UCS minimize distance, as does weighted
bidirectional Dijkstra. BFS minimizes hops. DFS finds a path without a
shortest-path guarantee.

Grey connections show the draft graph, including policy-excluded edges.
The graph joins routing pins directly. Distances come from the backend's
edge weights, which account for bends. The current draft has no verified
step-free connections. Avoid stairs cannot detect unrecorded barriers.
Use the planner for simulation only.

## Algorithm comparison

Live comparison passes the same endpoints, tuple of closures and accessibility
flags to five separate searches. Route sequences list node IDs. Timing varies
between reruns and the live view does not collect memory measurements.

Saved benchmarks reads Member 3's E-9 CSV and JSON files under `results/`.
All scenarios uses the committed means. Selecting a query shows its five
records before algorithm filtering. The original chart and table below the
interactive view always cover the full run. Missing values are omitted from
bars, while measured zeros remain in the table. A failed search can still
have measured time, expansions and memory usage.

## AI assistance disclosure

OpenAI Codex assisted with repository analysis, implementation of the Streamlit
interface and comparison dashboard, integration with team modules, test design, test execution and
documentation. The route algorithms, campus records and graph renderer come
from the existing team repository. AI assistance does not establish field
accuracy or accessibility.
