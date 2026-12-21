# Smart Campus Navigator for Air University

Air University, Islamabad · Artificial Intelligence Lab · G-01 · Maryam Wardah · 21 December 2026

Plan a simulated walk between 25 E-9 destinations, compare five Python searches and see how closures change the route. The planner uses 24 junctions, 63 two-way links and 228 trace points. A* is the default.

![Streamlit campus planner](docs/screenshots/phase5/campus.png)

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

## Try a closure

1. Select Futsal Ground (N19) and C Block (N21). Choose **Fit route**. A* returns 57.544 m.
2. Block E63 to see the 108.679 m detour. Reopen it to restore the direct route. Select multiple paths to test isolation.
3. Compare **Avoid stairs** with **Strict step-free**. Unknown access remains eligible only under the less restrictive policies. The strict mode cannot verify this journey.
4. Drag to orbit, right-drag to pan or scroll to zoom. Enable junctions in the sidebar for additional endpoints. Toggle labels and transparent buildings to inspect the trace.
5. Open **Live comparison** for this request or **Saved benchmarks** for the repeated experiment. A live reading alone cannot rank performance reliably.

| Open | E63 closed |
|---|---|
| ![Direct walk](docs/screenshots/phase5/e63.png) | ![Detour](docs/screenshots/phase5/detour.png) |

## Verify and reproduce

Run from the repository root in PowerShell. The benchmark below writes a separate run to preserve the submitted measurements.

```powershell
.\.venv\Scripts\python.exe -m cli --dataset data/campuses/e9 --audit
.\.venv\Scripts\python.exe -m cli --dataset data/campuses/e9 --start N19 --goal N21 --algorithm astar --block E63
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.benchmark --dataset data/campuses/e9 --scenarios evaluation/scenarios/e9.csv --repeats 100 --warmup 5 --out outputs/benchmark
```

The [saved comparison](results/algorithm_comparison.md) covers 18 scenarios and 90 records. The three weighted methods matched all 15 reachable minimum costs. Search time and traced Python allocation vary with the machine. The model and browser are outside those measurements.

## Architecture and repository guide

| Path | Role |
|---|---|
| `data/campuses/e9/`, `core/` | CSV loading, coordinate checks, positive weighted graph and per-request filters |
| `algorithms/` | FIFO BFS minimizes hops, stack DFS follows adjacency order, UCS uses accumulated cost, A* adds Euclidean distance, bidirectional Dijkstra searches from both ends |
| `app.py`, `frontend/` | Streamlit controls, Python agent result, metrics, Plotly dashboards and local Three.js component |
| `visualization/` | Ordered walking traces and NetworkX/Matplotlib graph |
| `blender/` | Procedural authoring, BLEND, GLB and mesh JSON exports |
| `evaluation/`, `results/` | NetworkX independent checks, repeated timing and Python allocation peaks |
| `tests/`, `docs/`, `report/` | Regression suite, integration notes and IEEE source |

The agent filters closed links in both directions and searches again. Both maps consume the same SearchResult. Reversing a traversal reverses its samples. A failed request clears the line and cost. Stationary requests have zero cost.

## Team and submission

| Member | Planned | Documented contribution and evidence |
|---|---:|---|
| 1 · Daniyal Haider (241947) | 35% | Graph, agent, search and policies · [handoff](docs/member1-final-handoff.md) · 9295537 |
| 2 · Sheikh Abdullah Bin Faisal (241869) | 15% | E-9 data, sketch and mapping · [handoff](docs/member2-handoff.md) · 568e522 |
| 3 · Zain Ali (241812) | 15% | Benchmark, tests and 2D visualization · [evaluation](docs/member3-evaluation.md) · 3e062be |
| 4 · Abdul Moeed Raza Kazmi (241920) | 35% | UI, comparison, E63, Blender, Three.js and integration · [application](docs/member4-application.md) · babaaf5 |

Percentages are planned effort. Git history records contributions without measuring hours.

[IEEE report and Overleaf instructions](report/README.md) · [Viva guide](docs/final-viva-guide.md) · [Requirements audit](docs/final-compliance.md)

The [material manifest](blender/materials/manifest.json) credits Poly Haven CC0 assets. Building outlines use © OpenStreetMap contributors (ODbL 1.0). Google Open Buildings height estimates use CC BY 4.0 with modified Copernicus Sentinel-2 data. Architectural additions including the Masjid dome and minaret are illustrative. ChatGPT and Codex assisted with planning, coding, data processing, procedural modelling, debugging, tests and writing. The project makes no field certification claim.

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
