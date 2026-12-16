# Member 1 backend handoff

This document describes the implemented backend contract and integration work
still needed. It does not claim a measured campus dataset, completed Blender
model, benchmark results or work completed by another member.

## Ownership and entry points

| Owner | Responsibility / handoff |
| --- | --- |
| Member 1 | Graph, loaders, search algorithms, heuristic, agent, filters, backend tests and AI/backend report sections |
| Member 2 | Verified map, node IDs, coordinates, distances, stairs/access information, sources and building measurements |
| Member 3 | Representative queries, repeated timing/memory measurements, comparisons, charts, 2D graph and integration testing |
| Member 4 | Blender/GLB/Trimesh pipeline, 3D rendering, Streamlit controls and final frontend integration |

The supported integration entry point is `NavigationAgent.plan()`. `algorithms.search()`
is a convenience facade returning the same result. Use the agent rather than
calling low-level algorithm functions from the UI: it validates the requested
algorithm/endpoints, applies closures and stairs filtering, prepares positions,
runs search and returns route distance and expansion information.

```python
from core.agent import NavigationAgent
from core.data_loader import load_campus

campus = load_campus('data/examples/synthetic_demo.json')
agent = NavigationAgent(campus)
result = agent.plan(
    'gate', 'parking', algorithm='bidirectional',
    blocked_edges=('library_parking',), avoid_stairs=True,
)
assert result.found and result.distance_m == 170
assert 'library_parking' not in result.edge_ids
payload = result.to_dict()
```

## Optional consumer envelope

`core.integration.plan_route()` accepts the same request options and produces a
single JSON-ready envelope with the original result, campus/policy context,
detached local/model route coordinates, per-edge segments and an evaluation row.
It snapshots generator closures once. Empty geometry represents no-route output;
model alignment is explicit and never changes graph costs. Memory is unmeasured.
See [backend integration](backend-integration.md) for the complete schema and
acceptance checks. Consumers can keep using NavigationAgent.plan directly.

## Shared contract

`plan(start, goal, *, algorithm='astar', blocked_edges=(), avoid_stairs=False, require_step_free=False)`
uses stable node IDs and edge IDs, not display names. Keys are exactly `bfs`,
`dfs`, `ucs`, `astar`, and `bidirectional` (weighted Dijkstra). `blocked_edges`
is an iterable of nonempty string edge IDs (not a string or mapping). Both filter
flags must be real booleans; malformed options raise clear ValueError/DatasetError. The same agent
can answer repeated queries. Filters affect only the current query.

`SearchResult` exposes:

- `algorithm`, `start`, `goal`, `found`.
- `path`: ordered node IDs including both endpoints; `edge_ids`: matching
  connections, one fewer than nodes when a route exists.
- `distance_m`, `hops`, `expanded_order`, `nodes_expanded`, `elapsed_s`.
- `to_dict()`: plain JSON-ready lists and values, with `None` serialized as null.

The result does not include campus ID, closure settings, accessibility certification
or memory usage. Keep the campus/query settings alongside it when saving or
rendering results. Results are immutable records, although the Campus object's
underlying data dictionary must still be treated as read-only by integrators.

| Situation | Expected behavior |
| --- | --- |
| Normal connected request | `found=True`, valid node/edge sequence, sum of edge distances |
| Start equals goal | One-node path, no edges, distance/hops zero, no expansions |
| Valid but disconnected destination | `found=False`, empty route tuples, `distance_m` and `hops` are `None` |
| Unknown endpoint or algorithm | `ValueError` |
| Unknown closed-edge ID | `DatasetError`, a subclass of `ValueError` |
| Invalid JSON dataset / missing dataset file | `DatasetError` during loading |

Treat errors separately from unreachable results. Clear any previously displayed
route before showing a new no-route result. Unknown closures are errors even
when the request starts and ends at the same node.

## Member 2: data boundary

The loader accepts versioned JSON files and CSV bundle directories. A bundle
contains metadata.json, locations.csv, connections.csv and test_queries.csv;
`load_campus()` dispatches by path type. See [CSV datasets](csv-datasets.md) for
implemented headers, defaults, geographic mode and validation diagnostics, and
[dataset format](dataset-format.md) for the normalized Campus contract.

| CSV field | Backend representation |
| --- | --- |
| `node_id` | Node `id` |
| `name` | Node display name |
| `x`, `y` in metres | Node `position_m: [x, y]` |
| `z` in metres | Optional node `elevation_m` (defaults to zero) |
| `floor` | Optional integer `floor`; never used as a substitute for elevation |
| `latitude`, `longitude` | Projected in CSV geographic mode using metadata origin; optional references in local mode |
| Connection `source`, `destination` | Edge `from`, `to` |
| `distance_m`, `stairs` | Positive walking length and a real boolean in normalized JSON |

Agree on stable connection IDs before collecting closures/queries. JSON edges
also require a name, accessibility status and source references. Preserve these
through metadata defaults or per-row source_ids. The adapter rejects missing
or unknown provenance rather than silently discarding sources.
See the complete JSON schema description for required fields and source records.

Use one documented origin and axis convention per campus: x east, y north, z
metric elevation. `geographic_to_local()` uses a campus-scale equirectangular
approximation. It returns metric coordinates but does not estimate indoor
locations, floor heights or walking distances. Record any indoor estimates and
uncertainty separately. Coordinates and model geometry must share the same frame.

Every edge must correspond to an actual direct walkway. The graph adds both
traversal directions automatically; reversed duplicates are invalid. Add
junction/bend nodes to preserve route shape. Self-loops and parallel edges are
currently unsupported. Store each campus separately; do not connect campuses
with an invented walking edge.

The JSON loader enforces `distance_m >= Euclidean endpoint distance`, within its
floating-point tolerance. This includes elevation and protects the A* heuristic.
Resolve inconsistent measurements rather than silently clamping values. Define
stairs/ramps/elevators with explicit connections; sharing x/y coordinates does
not create a floor connection. Stair avoidance permits paths with unknown
accessibility, so it must not be labeled verified wheelchair routing. The
optional require_step_free flag instead selects only declared verified_step_free
non-stair edges; it still depends on real data evidence. The current UI keeps
its existing avoid-stairs behavior. See
[accessibility and replanning](accessibility-replanning.md) for reviewed scenarios.

## Member 3: evaluation boundary

Use identical campus data, node IDs, closures and stairs settings for every
algorithm in a comparison. Validate route edges and costs against an independent
reference. UCS, A* and weighted bidirectional Dijkstra must match weighted optimal
costs. BFS minimizes hops; DFS is checked for validity/reachability, not optimality.

`nodes_expanded` counts neighbor-processing events. Goal pops that return without
examining neighbors do not count. Bidirectional processing counts each direction
separately, so it is not a count of unique locations. Its termination check can
finish without popping the destination. The trace can be used for visualization.

`elapsed_s` covers the search function, expansion tracing and parent reconstruction.
It excludes loading, graph filtering, position preparation, route-distance
summation and serialization. If timing the entire `agent.plan()` instead, label
that as end-to-end planning and apply the same boundary to every algorithm.
Repeat timings; the six-node fixture is too small for meaningful single-run
performance conclusions. Measure memory separately using tracemalloc and label
it peak Python allocation, not process RSS. Memory is not a SearchResult field.

The existing tests use a test-only Floyd-Warshall oracle and seeded varied graphs.
This establishes correctness on those cases, not performance on real campus data.
The team still needs at least 10 representative queries, all five algorithms,
all four required metrics, and tables/charts. No results are supplied by this
handoff beyond known synthetic fixture routes.

## Member 4: frontend and model boundary

Load the campus once and call the agent with IDs from that campus. Display route
names by looking up `campus.nodes[node_id]`; use `result.edge_ids` for exact edge
highlighting and closure controls. Re-run planning after endpoint, algorithm,
closure or stairs-option changes. The backend does not require Blender, Plotly,
Streamlit, NetworkX, Trimesh, collision detection or geometry imports.

For each route node, `core.coordinates.node_position()` returns `(x, y, z)` in
metres. Align GLB geometry to the same frame and preserve transformed vertices.
Use `core.alignment.ModelAlignment` with explicit campus model_alignment metadata
for the graph-to-mesh transformation. `core.validation.audit_campus()` compares
geographic and model control points without editing positions or search costs.
See [coordinate alignment](coordinate-alignment.md) for thresholds, anchors and
floor-transition rules. The local prototype's renderer remains planar; do not claim floor-aware visuals
until it uses elevation and explicit floor connections. Building/scenery meshes
are separate from the walking graph and do not create navigable routes.

The existing UI prototype is local, outside the Member 1 commit set. The `ui`
optional dependency group is retained for integration convenience; it is not
required to install or run the backend. Coordinate frontend changes and authorship
with Member 4 rather than including those files in this documentation commit.

## Acceptance checks and open work

Run from the repository root after installing `.[test]`:

```sh
python -m pytest tests/test_algorithms.py tests/test_core.py tests/test_data.py tests/test_csv_loader.py tests/test_alignment.py tests/test_accessibility.py tests/test_integration.py tests/test_cli.py -q
python -m cli --dataset data/examples/synthetic_demo.json --start gate --goal parking --algorithm all
```

Expected fixture distances: BFS 170 m; DFS 250 m for the supplied adjacency order;
UCS, A* and weighted bidirectional Dijkstra 160 m. Blocking `library_parking`
forces a 170 m shortest route. Blocking `gate_junction` disconnects gate from the
rest of the graph. For cafe-to-library, stair avoidance changes 40 m to 120 m.
Equal-cost path sequences can differ across weighted algorithms.

Member 1's next work is agreeing the implemented CSV contract and origin/source
metadata with Member 2, running the implemented alignment/audit checks against
measured data and independent model anchors, integration fixes if needed,
and the assigned report sections. Campus mapping, full evaluation, Blender
modeling and the final frontend are not claimed complete. Keep data collection
ethical, exclude restricted locations and personal information, and declare AI
assistance in the final report. Every member must understand the whole project.

## Final Member 1 package

The backend implementation and synthetic verification are complete. Final
acceptance records and the remaining team inputs are in
[Member 1 final handoff](member1-final-handoff.md). Use
`python scripts/verify_backend.py` to reproduce the backend checks. The
[LaTeX source contribution](../report/README.md) and [viva guide](member1-viva.md)
complete Member 1's preparation; final team report/data/model acceptance remains
conditional on actual inputs and results.
