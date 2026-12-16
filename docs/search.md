# Search algorithms and result contract

All implementations use the standard library only: `deque` for BFS, an explicit
stack for DFS, and `heapq` for UCS/A*/bidirectional Dijkstra.
No library shortest-path function is used.
UCS and A* share priority-queue relaxation code; UCS has a zero heuristic.

## Python API

```python
from core.data_loader import load_campus
from algorithms import ALGORITHMS, SearchResult, search

campus = load_campus("data/examples/synthetic_demo.json")
result = search(campus, "gate", "parking", algorithm="astar",
                blocked_edges=("library_parking",), avoid_stairs=False)
print(result.path, result.distance_m)
print(result.to_dict())
```

`search` accepts a validated `Campus`, with IDs from that campus. Unknown
algorithms, endpoints or closures raise `ValueError` (`DatasetError` for unknown
closure IDs). A known destination with no available route returns a normal
result with `found=False`. Even start-equals-goal requests validate closures.

## Filtering and replanning

The facade and NavigationAgent.plan both accept `require_step_free=False` in
addition to `avoid_stairs=False`. Both flags require real booleans. Stair
avoidance removes stairs only; the stricter option removes stairs and all edges
not declared verified_step_free. It does not certify physical access.

Closures accept iterable nonempty string edge IDs, deduplicate repeats, and apply
in both directions. Strings/bytes, mappings, None, invalid IDs and malformed
items raise DatasetError. Filters are rebuilt for each request, including after
failure; no closure state or previous result is reused. Same-endpoint requests
still validate filter options. Result fields and algorithm guarantees are
unchanged. See [accessibility and replanning](accessibility-replanning.md).

## Guarantees

| Algorithm key | Search rule | Guarantee |
| --- | --- | --- |
| `bfs` | FIFO queue, discover once | Fewest edges |
| `dfs` | LIFO stack, expand once | A valid route if reachable |
| `ucs` | Lowest cumulative distance | Minimum distance |
| `astar` | Lowest cumulative distance plus straight-line estimate | Minimum distance with the validated coordinate/distance contract |
| `bidirectional` | Dijkstra from both endpoints with two priority queues | Minimum distance on the undirected graph |

Weighted bidirectional Dijkstra retains the best complete route found so far.
It cleans stale heap entries before reading frontier minima and stops only when
`min_forward + min_backward >= best_complete_cost` (or a frontier is exhausted).
A first meeting is only a candidate. The route joins the two parent chains.
This replaces the prototype's hop-based bidirectional BFS.

A* uses Euclidean distance in local 3D metre coordinates
(`elevation_m` defaults to zero).
The loader checks each edge against endpoint straight-line distance (within its
numeric tolerance); this gives the heuristic its lower-bound property, subject
to normal floating-point rounding. Removing edges for closures or stairs keeps
that property. UCS/A* update a node when a cheaper route is found and skip stale
priority-queue entries. A discovered goal does not end weighted search until it
is popped as the best remaining candidate.

Ties follow dataset adjacency order; priority queues use insertion counters.
Identical inputs produce identical routes and expansion traces, but elapsed
times naturally vary. DFS uses a stack, so it does not depend on recursion depth.

## Shared `SearchResult`

| Field/property | Meaning |
| --- | --- |
| `algorithm`, `start`, `goal` | Algorithm key and requested endpoint IDs |
| `found` | Whether a route exists under the current filters |
| `path` | Ordered tuple of node IDs, including endpoints |
| `edge_ids` | Ordered tuple of connections between consecutive path nodes |
| `distance_m` | Sum of route edge lengths; `None` if unreachable |
| `hops` | Number of route edges; `None` if unreachable |
| `expanded_order` | Node IDs whose adjacency was examined, in order |
| `nodes_expanded` | Count of expansion events |
| `elapsed_s` | Search plus parent-chain reconstruction time in seconds |

Goal pops that return immediately are not expansions. Bidirectional search
counts neighbor examination in each direction; a node examined from both sides
counts twice. Dijkstra expands one settled node at a time, rather than BFS
layers. Include these definitions with comparison tables instead of treating
all counts as unique visited nodes.

For start equal to goal, `found=True`, `path=(start,)`, distance and hops are zero,
and no nodes are expanded. For an unreachable goal, both route tuples are empty
and distance/hops are `None`. `to_dict()` converts tuples to lists and includes
the computed properties, so results serialize as strict JSON with `null` costs.

Timing excludes campus loading, adjacency/filter preparation, route-distance
summation and JSON serialization. It includes expansion tracing. On this tiny
graph it is noisy; it is not a benchmark conclusion. Peak memory measurement,
repeated timings and report charts belong to the next evaluation stage.

## Verification

Tests compare all endpoint pairs on the synthetic campus against an independent
Floyd-Warshall oracle for minimum distance and minimum hop count. Scenarios
include closures, all edges blocked, disconnected destinations, stairs filtering,
same endpoints, invalid requests, relaxation of expensive discovered routes,
stale heap entries, deterministic results, and valid route/edge reconstruction.
Seeded additional graphs vary cycles, frontier widths and disconnections. DFS
is checked for reachability and route validity, not optimality. CLI tests check
JSON output, exit codes and repeated closure options.

## Member 1 module ownership

- `algorithms/{bfs,dfs,ucs,astar,bidirectional}.py`: individual implementations.
- `algorithms/_common.py`: parent reconstruction and shared priority search.
- `core/graph.py`: Campus / WeightedGraph and undirected adjacency.
- `core/data_loader.py`: JSON/CSV path dispatch, common validation and catalog loading.
- `core/csv_loader.py`: strict CSV parsing, metadata/provenance, coordinates and query loading.
- `core/accessibility.py`: per-request closures and stair filtering.
- `core/coordinates.py`: node elevations and campus-scale geographic projection.
- `core/heuristics.py`: Euclidean heuristic factory.
- `core/alignment.py`: reversible explicit model transform; never changes search weights.
- `core/validation.py`: coordinate/model/floor/connectivity audit reports.
- `core/agent.py`: NavigationAgent orchestration.
- `core/result.py`: shared immutable result type; `core/errors.py`: dataset errors.
- `core/integration.py`: copied geometry and context/evaluation export from one plan.

`algorithms.search` remains the UI/CLI-compatible search facade.
The UI and CLI import the top-level modules. The preferred backend API is:

```python
from core.agent import NavigationAgent
from core.data_loader import load_campus

agent = NavigationAgent(load_campus("data/examples/synthetic_demo.json"))
result = agent.plan("gate", "parking", algorithm="bidirectional")
assert result.distance_m == 160
```

The low-level functions accept a validated undirected adjacency dictionary and
return `(path_nodes, path_edge_ids, expanded_order)`. They assume known endpoints
and valid positive costs. Use the agent for input checks and SearchResult output.

Run the backend and CLI tests from the repository root:

```sh
python -m pytest tests/test_algorithms.py tests/test_core.py tests/test_data.py tests/test_csv_loader.py tests/test_alignment.py tests/test_accessibility.py tests/test_integration.py tests/test_cli.py -q
```

Backend setup needs `.[test]` only. The optional local frontend and its UI tests
are outside Member 1's documentation commit. Runtime benchmarking remains Member
3's responsibility. Python 3.12 is the agreed project target; the existing 3.9
environment is also supported. See [the team handoff](backend-handoff.md) for
integration boundaries and remaining work.

Alignment transforms are for Member 4's route/model integration. A* still uses
original graph metre coordinates; scaling a model does not scale search costs.
The audit compares reference points and validates floor connections; it does not
change the algorithm guarantees or SearchResult fields. See
[coordinate alignment](coordinate-alignment.md).

## Optional integration envelope

`core.integration.plan_route()` preserves the original result dictionary and
adds copied route coordinates/segments plus request and evaluation context.
Its envelope schema_version is separate from the campus dataset schema. Model
transforms affect only exported geometry; evaluation timing is the original
search/reconstruction measurement, and memory_peak_bytes remains None until
Member 3 measures it. See [backend integration](backend-integration.md).
