# Smart Campus Navigator — Air University E-9

The Streamlit planner opens the [textured 3D campus](docs/screenshots/phase5/campus.png).
Select endpoints in the sidebar or click a map label. Use **Fit route** to
inspect the path, **Top view** for north-up orientation, or **2D graph**
for the schematic view. Both views use the same Python search result.

The Streamlit component sends ordered walking traces and closures to Three.js.
It maps local metres from (east, north, up) to (east, up, −north) at N01.
Route updates reuse the scene. The browser can cache the versioned GLB
when switching views. See the [developer instructions](docs/member4-application.md#dependencies-browser-checks-and-troubleshooting)
for rebuilding the local bundle. Codex assisted with the viewer, integration
and automated checks, as disclosed in the [Member 4 notes](docs/member4-application.md).

### Run the application (Windows PowerShell)

From a fresh clone with Python 3.12, run these commands at the repository root.
Skip the first line if the project virtual environment already exists.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test,eval,ui]"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL printed by Streamlit. Use a recent WebGL 2 browser with
hardware acceleration. The app serves the bundled Three.js code and 26.91 MB
GLB locally. Blender and Node.js are unnecessary for normal use. If loading
fails, use **2D graph**, check that the GLB and viewer bundle are present,
and see [viewer setup and troubleshooting](docs/member4-application.md#interactive-3d-campus).

**Simulation only.** Walking geometry, entrances and accessibility await
field checks. Thirteen candidate paths intersect mapped outlines. The
E63 connection exists according to a campus user. Its 57.544 m cost and
alignment are estimates. See [data sources](data/campuses/e9/data_sources.md),
[model and texture credits](docs/member4-application.md#data-and-credits)
and the [Three.js MIT license](frontend/viewer/public/THREE-LICENSE.txt).

## Member 1 backend

Air University AI Lab, Group 01. Member 1 implements the weighted walking graph,
five search algorithms, admissible heuristic, goal-based agent, path closures,
stair filtering and backend tests. This branch contains the backend handoff;
measured campus data, benchmarking and the final frontend have separate owners.

## Install and run

Use Python 3.12 for team integration. The existing implementation is also
compatible with Python 3.9+. Final backend checks passed on Python 3.9.6 and
Python 3.12.16; the separate local UI checks passed on Python 3.9.6.
Run commands from the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools
python -m pip install -e '.[test]'
python -m pytest tests/test_algorithms.py tests/test_core.py tests/test_data.py tests/test_csv_loader.py tests/test_alignment.py tests/test_accessibility.py tests/test_integration.py tests/test_cli.py -q
```

The backend has no third-party runtime dependencies. Pytest is a test dependency;
plotting libraries are optional and unnecessary for these commands.

```sh
python -m cli --dataset data/examples/synthetic_demo.json \
  --start gate --goal parking --algorithm all
python -m cli --dataset data/examples/synthetic_demo.json \
  --start gate --goal parking --algorithm bidirectional --block library_parking
```

The installed `smart-navigator` command accepts the same arguments. Repeat
`--block EDGE_ID` for multiple closures; `--avoid-stairs` removes stair edges.
`--require-step-free` additionally permits only non-stair edges declared
verified_step_free. It relies on dataset evidence, not physical certification.
Routing exit codes: `0` found, `1` unreachable, `2` invalid input. Without route
arguments, the CLI validates the campus catalog; `--require-ready` additionally
checks assignment counts, connectivity and collected status.

## Python interface

```python
from core.agent import NavigationAgent
from core.data_loader import load_campus

campus = load_campus('data/examples/synthetic_demo.json')
agent = NavigationAgent(campus)
result = agent.plan('gate', 'parking', algorithm='bidirectional')
assert result.found and result.distance_m == 160
print(result.path)
print(result.to_dict())
```

Integrators may also use `from algorithms import search` with the same arguments:
`search(campus, start, goal, algorithm='astar', blocked_edges=(), avoid_stairs=False, require_step_free=False)`.
The result is the shared `SearchResult`; the agent never imports the frontend.

## Modules

```text
algorithms/                 BFS, DFS, UCS, A*, weighted bidirectional Dijkstra
  _common.py                Shared parent reconstruction and priority search
  search.py                 Stable search facade
core/
  graph.py                  Campus / WeightedGraph and undirected adjacency
  data_loader.py            JSON/CSV dispatch, validation and catalog loading
  csv_loader.py             CSV parsing, normalization, provenance and query loading
  coordinates.py            Local (x, y, z) positions and geographic conversion
  alignment.py              Explicit graph/model transform and inverse
  validation.py             Coordinate, floor, alignment and connectivity audit
  heuristics.py             Straight-line heuristic factory
  accessibility.py          Temporary closures and stair filtering
  agent.py                  NavigationAgent orchestration
  integration.py            Detached route geometry, request context and evaluation record
  result.py                 SearchResult and JSON-ready serialization
  errors.py                 DatasetError (a ValueError subtype)
cli.py                      Validation and route-search command line
data/                      Synthetic example and empty campus templates
tests/                     Algorithm, core, dataset and CLI tests
docs/                      Dataset format, API, handoff and chunk plan
```

## Guarantees and limits

| Algorithm key | Guarantee on a validated campus graph |
| --- | --- |
| `bfs` | Fewest connections, not necessarily minimum distance |
| `dfs` | A route if reachable; no optimality guarantee |
| `ucs` | Minimum weighted distance |
| `astar` | Minimum distance with the validated Euclidean lower bound |
| `bidirectional` | Minimum weighted distance using bidirectional Dijkstra |

The graph is undirected with strictly positive finite distances. Weighted
bidirectional search uses two heaps and a frontier lower-bound termination rule;
it does not stop at the first meeting. Nodes may carry `elevation_m` and `floor`.
The loader checks edge costs against 3D straight-line distances before A* runs.

On the supplied synthetic query, UCS/A*/bidirectional return **160 m over four
connections**, while BFS returns **170 m over three connections**. These are
fixture correctness examples, not real-campus measurements or performance claims.

Known but unreachable endpoints return `found=False`, empty paths and null
cost/hop values. Unknown endpoints, algorithms or closures raise errors. Filters
apply per request without changing the dataset. Avoiding stairs alone does not
certify wheelchair accessibility. Filter booleans and closure input types are
validated explicitly; reopening a path means omitting its ID on the next call.

## Current handoff status

- Chunks 1–7 are implemented and published: backend, loaders, audits, policies
  and consumer contract. Member 1 report/handoff material is prepared for final review.
- The tests cover all synthetic endpoint pairs, independent weighted/hop reference
  costs, varied graphs, bidirectional stopping, closures, stairs, invalid input,
  unreachable goals, elevations and the CLI.
- The catalog templates are separate from the populated E-9 CSV draft in
  `data/campuses/e9`. The demo is invented and
  intentionally below the assignment minimums.
- CSV ingestion is implemented for locations, connections and test queries,
  with metadata, source references and optional geographic projection. Use
  `load_campus('data/examples/synthetic_csv')` or `load_csv_campus(...)`.
  Existing JSON behavior is unchanged. Real-data review remains pending.
- Coordinate-alignment preparation is implemented with explicit scale/rotation/
  translation, model anchors and JSON audit diagnostics. The new multi-floor
  synthetic fixture rehearses the workflow; real surveying/model alignment still
  needs Member 2/4 inputs and review.
- Repeated runtime measurements, peak memory measurements and charts belong to
  Member 3. No experimental benchmark results are claimed here.
- The interactive UI above uses this backend. The CLI runs independently.

For the CSV schema, origin conventions and diagnostics, see
[CSV datasets](docs/csv-datasets.md). Try the bundle from the CLI:

```sh
python -m cli --dataset data/examples/synthetic_csv --start gate --goal parking --algorithm bidirectional
```

Check the synthetic alignment/floor fixture without changing graph coordinates:

```sh
python -m cli --dataset data/examples/synthetic_alignment.json --audit
```

See [coordinate alignment](docs/coordinate-alignment.md) for transforms, metadata,
checks, thresholds and the real-data handoff checklist.

See [accessibility and replanning](docs/accessibility-replanning.md) for the two
policies, synthetic closure/reopening scenarios, error behavior and CLI examples.

For Member 3/4 consumers, `core.integration.plan_route()` returns the original
result plus copied 3D/model geometry, closure/policy context and a flat evaluation
row. It does not run benchmarks or measure memory. See
[backend integration](docs/backend-integration.md) for the versioned envelope,
error/no-route behavior, timing boundaries and acceptance checks.

Start with the [team handoff](docs/backend-handoff.md), then use the
[API and metric definitions](docs/search.md), [dataset format](docs/dataset-format.md)
and [Member 1 chunk plan](docs/backend-chunks.md).

The final submission requires the team's real dataset, evaluation, IEEE LaTeX
report and citations. Member 1 owns related work, AI methodology and backend
implementation sections, with shared abstract/conclusion and ethics duties.
Code and documentation were prepared with Codex assistance; declare this in the
report and ensure each member understands the implementation for the viva.
Use genuine individual commits. The user handles all pushes and final merges.

## Member 1 final verification and report

```sh
.venv/bin/python scripts/verify_backend.py
```

This runs the backend suite and ten deterministic CLI acceptance checks. It
intentionally verifies that the synthetic fixtures remain below real-data
submission readiness. No Git actions or benchmark files are produced.

Use the [final handoff](docs/member1-final-handoff.md),
[viva guide](docs/member1-viva.md) and [LaTeX report contribution](report/README.md).
The implementation is complete for Member 1's synthetic-data scope. Measured
campus acceptance, actual benchmarking, independent mesh alignment and the
combined team report remain pending the assigned team inputs. Do not equate
this handoff with a complete real-campus deployment or final main merge.

## Member 3 — evaluation, testing and 2D visualization

```sh
python -m pip install -e '.[test,eval]'
python -m evaluation.benchmark --repeats 100 --warmup 5     # E-9: 5 algorithms x 18 scenarios -> results/
python -m visualization.graph_2d --start N16 --goal N12 --algorithm all
python -m pytest tests/test_evaluation.py -q
```

The benchmark measures path cost, expanded nodes, repeated `perf_counter` timing
and separate `tracemalloc` peak memory. It checks every route against an
independent NetworkX shortest-path calculation and writes CSV tables, charts, a
LaTeX table and report macros to `results/`. The results use Member 2's E-9 draft
network (49 locations, 63 connections, 228 trace points, status `template`).
The campus user confirmed E63 exists between Futsal Ground and C Block.
Its alignment and 57.544 m cost are estimates. Accessibility is unknown.
These simulation results must be rerun after the field survey.
See the [Member 3 evaluation handoff](docs/member3-evaluation.md).
