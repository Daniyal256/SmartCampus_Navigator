# Search algorithms and result contract

All implementations use the standard library only: `deque` for BFS, an explicit
stack for DFS, and `heapq` for UCS/A*. No library shortest-path function is used.
UCS and A* share priority-queue relaxation code; UCS has a zero heuristic.

## Python API

```python
from smart_navigator.data import load_campus
from smart_navigator.algorithms import ALGORITHMS, SearchResult, search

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

## Guarantees

| Algorithm key | Search rule | Guarantee |
| --- | --- | --- |
| `bfs` | FIFO queue, discover once | Fewest edges |
| `dfs` | LIFO stack, expand once | A valid route if reachable |
| `ucs` | Lowest cumulative distance | Minimum distance |
| `astar` | Lowest cumulative distance plus straight-line estimate | Minimum distance with the validated coordinate/distance contract |
| `bidirectional` | BFS from both endpoints; expand the smaller frontier one complete layer at a time | Fewest edges on the undirected graph |

Bidirectional BFS considers meeting candidates across a complete layer and
reconstructs the path using both parent maps. It is not bidirectional UCS.
It must not be described as distance-optimal when edge weights differ.

A* uses Euclidean distance from the node to the goal in local metre coordinates.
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
counts twice. Its full-layer work includes nodes examined after a possible
meeting was found within that layer. These definitions should accompany future
comparison tables rather than treating all counts as unique visited nodes.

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
