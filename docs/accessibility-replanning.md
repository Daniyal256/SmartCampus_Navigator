# Accessibility, path closures and replanning

Chunk 6 reviews Member 1's request filtering and repeated planning using synthetic
data. No physical accessibility or real route measurements are claimed. The UI's
existing stair-avoidance control continues to use the same defaults. The new
stricter policy is available through the backend and CLI for future integration.

## Policy definitions

| Options | Edges available to search |
| --- | --- |
| Defaults | All graph edges except explicitly blocked connections |
| `avoid_stairs=True` | Also exclude edges whose stairs boolean is true |
| `require_step_free=True` | Also exclude all stairs and any edge not declared `verified_step_free` |
| Both flags true | Same edge set as require_step_free alone |

An unknown or `not_step_free` non-stair path remains usable in ordinary walking
mode and stair-avoidance mode. This preserves the meaning of the existing UI
checkbox. The stricter policy excludes those paths. It relies on declarations
in the dataset and does not itself verify ramps, widths, gradients, elevators or
wheelchair usability. Status declarations in the new fixture are fictitious.

Data loading already requires a stairs boolean, a known accessibility status,
and consistent optional connection_type. A declared stairs edge cannot be marked
verified_step_free. Model/building geometry cannot make an edge traversable.

## API and restoration

```python
from core.agent import NavigationAgent
from core.data_loader import load_campus

campus = load_campus('data/examples/synthetic_accessibility.json')
agent = NavigationAgent(campus)

baseline = agent.plan('lab_ground', 'lab_upper')
step_free = agent.plan('lab_ground', 'lab_upper', require_step_free=True)
closed = agent.plan('lab_ground', 'lab_upper', require_step_free=True,
                    blocked_edges=('vertical_ramp',))
reopened = agent.plan('lab_ground', 'lab_upper', require_step_free=True)

assert baseline.distance_m == 17
assert step_free.distance_m == 30
assert not closed.found and closed.distance_m is None
assert reopened.path == step_free.path
```

Each call starts from the original campus graph and receives its entire current
closure set. The agent does not retain blocked IDs or accessibility settings
between requests. Reopening means leaving an edge ID out of the next call's set.
There is no separate stateful close/reopen API and no route cache to invalidate.
Two agents/campuses do not share filters. Previously returned results remain
unchanged, including when a later query becomes unreachable.

`algorithms.search()` exposes the same `require_step_free=False` keyword as the
agent. `Campus.adjacency()` and `available_edges()` use the same policy. Both
flags must be real booleans; strings, integers and None are rejected with
ValueError rather than silently enabling a filter.

`blocked_edges` accepts a list, tuple, set or generator of nonempty string IDs.
Duplicates are harmless and are deduplicated. Strings/bytes, mappings, None,
non-iterables and invalid element types raise DatasetError. Unknown IDs are
errors even if an accessibility policy would already exclude them, or the start
and goal are identical. IDs are matched exactly; no whitespace or name-based
correction is guessed. A valid closure removes the connection in both directions.

Unknown/malformed algorithm and endpoint requests raise ValueError rather than
unhandled unhashable-key errors. Request failures do not change future plans.
DatasetError is a ValueError subtype; malformed requests are different from a
valid no-route result.

## Synthetic acceptance scenarios

`synthetic_accessibility.json` extends the existing multi-floor alignment fixture.
It adds an unknown-status lift and a declared non-step-free lift. Existing
non-stair paths, including the long schematic ramp, are assigned fictitious
verified_step_free statuses. The fixture is outside the UI catalog and remains
below the assignment's real-data requirements.

The following costs apply to ground-lab to upper-lab using UCS, A* or weighted
bidirectional Dijkstra:

| Scenario | Expected distance |
| --- | --- |
| Ordinary walking | 17 m using the unknown-status lift |
| Avoid stairs | 17 m; a non-stair unknown route is still allowed |
| Require declared step-free paths | 30 m via the ramp |
| Block unknown_lift | 20 m via non_step_free_lift |
| Block both lift edges | 28 m via stairs |
| Block both lifts and avoid stairs | 30 m via the ramp |
| Require step-free and block vertical_ramp | Unreachable |
| Reopen the ramp while requiring step-free | 30 m again |

BFS guarantees minimum connections; DFS guarantees a valid route if one exists.
Do not require either to match weighted shortest distance. A valid request with
start equal to goal returns one node and zero cost, even when every edge is
blocked. An unreachable query returns empty path/edge tuples and null cost/hops;
consumers must clear previous highlights when displaying it.

## CLI

```sh
python -m cli --dataset data/examples/synthetic_accessibility.json \
  --start lab_ground --goal lab_upper --require-step-free

python -m cli --dataset data/examples/synthetic_accessibility.json \
  --start lab_ground --goal lab_upper --require-step-free --block vertical_ramp
```

The first exits 0 with a 30 m route; the second exits 1 with found=false. Invalid
closure IDs or filter options exit 2. Repeat --block for multiple connections.
The new flag is for routing, not standalone dataset validation/auditing.

SearchResult fields remain unchanged. Keep closure IDs, selected policy and
campus ID beside the result when logging a scenario. Runtime still excludes
filtering/adjacency preparation; Member 3 must use a consistent timing boundary.

## Verification and team handoff

`tests/test_accessibility.py` checks known costs, all endpoint pairs and all five
algorithms against a test-only Floyd-Warshall oracle on explicitly allowed edge
sets. It checks route edges, weighted optimality or BFS hop optimality as
appropriate, no-route serialization, closure directionality, toggling, repeated
planning, result immutability, separate agents, invalid requests and the CLI.
The existing UI tests run with default options and remain compatible.

```sh
python -m pytest tests/test_accessibility.py -q
```

Member 2 still needs to verify actual stairs, ramps, entrances, lift availability
and status evidence. Member 3 can reuse the scenario definitions for later
benchmarking, with real query coverage and clear policy labels. Member 4 should
pass the complete current closure set on each plan, handle no-route output and
label any future stricter control according to the dataset's declared status.
The current UI has not been changed to add that control. No synthetic declaration
should be carried into the collected dataset as verified real-world evidence.
