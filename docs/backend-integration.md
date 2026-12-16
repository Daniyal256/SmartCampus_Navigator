# Member 1 integration contract for evaluation and rendering

Chunk 7 adds a dependency-free adapter and consumer-contract tests. It prepares
Member 1's backend for Members 3/4 without implementing their benchmark runner,
charts, GLB processing or final UI. Actual integration with their code and real
campus data remains a joint acceptance step.

## One planning call and one exported envelope

```python
import json
from core.data_loader import load_campus
from core.integration import plan_route

campus = load_campus('data/examples/synthetic_accessibility.json')
envelope = plan_route(campus, 'lab_ground', 'lab_upper',
                      algorithm='bidirectional', require_step_free=True)
assert envelope['result']['distance_m'] == 30
assert envelope['request']['require_step_free'] is True
assert envelope['evaluation']['path_cost_m'] == 30
json_text = json.dumps(envelope, allow_nan=False)
```

`plan_route(campus, start, goal, *, algorithm='astar', blocked_edges=(),
avoid_stairs=False, require_step_free=False)` calls NavigationAgent.plan once.
It uses the existing request validation, filtering and result semantics. The
original agent, algorithms.search facade and SearchResult fields are unchanged.
The current UI can continue calling the facade without adopting this adapter.

The new envelope has schema_version=1 and these fields:

| Field | Meaning |
| --- | --- |
| `campus_id`, `dataset_status` | Identify the campus and collected/synthetic/template status |
| `request` | Start, goal, algorithm, deduplicated/sorted closure IDs and both access flags |
| `result` | Existing SearchResult.to_dict() with its original fields |
| `route` | Node IDs, display labels, 3D coordinates and per-edge segments |
| `evaluation` | Flat record carrying the same request context, costs and timing boundaries |

Closures are snapshotted once before planning, including one-shot generators, so
exported context matches the graph that was searched. Returned lists/dictionaries
are detached from campus data and future requests. Treat the envelope as a
snapshot: changing one field after creation does not recompute the other fields.

## Member 4: route geometry

`route` contains:

- `node_ids` and `labels`, in route order.
- `local_coordinates`: `[x, y, z]` per route node, using the graph's original
  metric positions and elevations. `local_coordinate_units` is `metres`.
- `model_coordinates`: transformed points when model_alignment is declared;
  otherwise None. Missing alignment is not silently treated as calibrated identity.
- `model_alignment_applied`: whether the explicit metadata transform was applied,
  not whether a survey/model alignment has been independently verified.
- `model_transform`: scale, Z rotation and translation used, or None.
- `segments`: exact edge IDs, traversal endpoints, walking distance, stairs,
  accessibility declaration, connection type and endpoint coordinates in each frame.

Every segment follows the actual returned edge order. Model transformations affect
visual coordinates only. Segment distances, total route cost and heuristic inputs
stay in graph metres. A non-unit transform does not scale the reported walking
length. Run the existing alignment audit with independent model anchors before
claiming real overlay accuracy. See [coordinate alignment](coordinate-alignment.md).

```python
from core.data_loader import load_campus
from core.integration import plan_route

campus = load_campus('data/examples/synthetic_alignment.json')
envelope = plan_route(campus, 'lab_ground', 'lab_upper')
assert envelope['route']['local_coordinates'][-1] == [45, 10, 3.5]
assert envelope['route']['model_coordinates'][-1] == [90, 245, 5.5]
assert envelope['result']['distance_m'] == 28
```

These are route-node polylines. Segment geometry currently consists of endpoint
pairs; the adapter does not reconstruct hidden bends, trace around building
meshes or infer collision-free paths. Member 2 must add actual bend/junction nodes.
Member 4 should use local or model coordinates consistently for both the scene
and its route overlay. The local prototype renderer remains planar until adapted.

When found=false, node IDs, labels, local coordinates and segments are empty.
Model coordinates are empty when an explicit transform exists, and None when it
does not. Clear both previous route layers on every new result before drawing.
When start equals goal, geometry contains one node and no segments, with zero
cost/hops. An invalid request raises ValueError/DatasetError and returns no
partial envelope; handle that as a request error separately from unreachable.

## Member 3: evaluation record

`evaluation` contains scalar columns suitable for csv.DictWriter/Pandas:

| Column | Meaning |
| --- | --- |
| `campus_id`, `dataset_status` | Dataset identity/provenance context |
| `start`, `goal`, `algorithm` | Exact query and algorithm |
| `blocked_edges_json` | JSON array encoded as a string for stable CSV serialization |
| `avoid_stairs`, `require_step_free` | Exact filter policy |
| `found`, `path_cost_m`, `hops` | Route status and cost; unreachable cost/hops are None |
| `nodes_expanded` | Existing neighbor-processing event count |
| `search_elapsed_s` | The same value as result.elapsed_s |
| `timing_scope` | `search_and_reconstruction` |
| `memory_peak_bytes` | None: this adapter performs no memory measurement |
| `path_node_ids_json` | Route node sequence encoded as a JSON array string |

Never substitute zero for unmeasured memory or an unreachable route's cost.
Search timing includes tracing and parent reconstruction, but excludes loading,
filtering, coordinate preparation, envelope/segment construction, transforms and
serialization. Timing the wrapper externally measures a larger boundary: label
that separately. Use repeated timings and separate tracemalloc measurements
under a consistent policy; the wrapper is not a benchmark framework.

Consumers can collect `evaluation` records for their selected query/algorithm
combinations. The tests exercise that pattern and CSV/JSON serialization; no
experimental results files or benchmark claims are produced by this chunk.

```python
import csv
import io
from core.data_loader import load_campus
from core.integration import plan_route

campus = load_campus('data/examples/synthetic_csv')
row = plan_route(campus, 'gate', 'parking')['evaluation']
stream = io.StringIO()
writer = csv.DictWriter(stream, fieldnames=list(row))
writer.writeheader()
writer.writerow(row)
assert row['memory_peak_bytes'] is None
```

For independent correctness comparisons: UCS/A*/weighted bidirectional Dijkstra
must match minimum weighted cost on the same filtered graph; BFS minimizes hops,
and DFS is checked for route validity/reachability. Equal-cost routes may use
different node sequences. See [metric definitions](search.md) and
[policy scenarios](accessibility-replanning.md).

## Acceptance checks and remaining integration

The backend tests cover all five algorithms across supplied query fixtures,
JSON/CSV route parity, one-shot closure iterators, strict filtering, blocked and
reopened paths, explicit no-alignment behavior, floor elevations, transformed
coordinates, unchanged costs, isolated exported data, CSV records and bad requests.
The existing UI tests still use the original facade to verify compatibility.

```sh
python -m pytest tests/test_integration.py -q
```

Before final team acceptance:

1. Member 2 supplies measured data with stable IDs and shared coordinate metadata.
2. Member 3 confirms repeated runtime/memory boundaries, query coverage and the
   four required metrics; this adapter's memory field remains unmeasured until then.
3. Member 4 confirms model axes/units and overlay placement, updates controls to
   pass current policies, and clears stale routes on no-route/error cases.
4. Run contract tests plus the team's actual evaluation/frontend integration tests.
   The synthetic fixture checks are not a substitute for those external modules.

All synthetic geometry and access declarations remain labeled as invented.
Nothing here verifies physical accessibility, a real survey or a final model.
