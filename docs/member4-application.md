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

## Walking geometry

Run `python -m scripts.trace_diagnostic` to regenerate [the overlay](e9-traces.png).
Red marks entire edges listed for review in field_checks.csv. It does not
establish the location of a collision or prove other paths clear.

`visualization.route_geometry.load_traces(campus, path)` validates ordered
CSV traces in the local N01 frame (east, north, up in metres). This planar
source uses Z = 0. Pass the returned mapping and a SearchResult to
`route_polyline(campus, traces, result)`. It returns XYZ tuples, one point
for a stationary journey or an empty tuple when unreachable. Filters are
applied by the agent before assembly. Use result.distance_m for costs.
No model alignment is declared. The existing 2D graph remains schematic.

## Phase 4A Blender geometry checkpoint

[Open the editable model](../blender/e9_campus.blend) or inspect the
[preliminary isometric render](e9-isometric.png). This simulation uses
Blender 4.5.0 LTS, bundled Python 3.11.11, bpy, bmesh and mathutils.
It requires no additional packages. Keep the project virtual environment
for Streamlit and pytest. Run these PowerShell commands from the repository root.

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 4.5\blender.exe'
& $blender --version
& $blender .\blender\e9_campus.blend
```

Save manual edits under a different filename before regenerating. Generation
replaces the generated file. The validation command opens the saved file,
checks it against the dataset, then compares it with a fresh build in memory.

```powershell
& $blender --background --factory-startup --python-exit-code 1 --python blender/generate_campus.py
& $blender --background --factory-startup --python-exit-code 1 blender/e9_campus.blend --python blender/validate_campus.py
```

Append `-- --preview` to the generation command to also replace the one
1920 × 1200 Cycles preview. Repeatability is evaluated on scene objects,
coordinates, topology and materials. Blender binary headers can vary.

### Reading the model

One Blender unit is one metre. X points east, Y north and Z up. N01 remains
at (0, 0, 0), corresponding to 33.713734° N, 73.026449° E. The local CSV
coordinates are already projected. There is no recentering, geographic
reprojection or calibrated model transform. Validation allows 0.00004 m
for Blender's single-precision storage. No independent field anchors exist.

- **Buildings and Labels.** B02, B07, B09, B10, B15, B16, B17, B21 and B22
  use metadata polygons checked against building_dimensions.csv. Triangulated
  roofs and bases retain concave corners. Walls, roof colours and raised ID
  labels are illustrative. Twelve other site records use their existing node
  markers only. Select an object to read its custom properties.
- **Walking_Paths.** E01–E62 are editable poly curves with 222 ordered points
  at Z = 0. A shared profile in Reference_Geometry draws a nominal 2 m wide,
  0.04 m thick surface for visibility. Neither dimension is surveyed.
  Graph weights are preserved separately. Teal indicates candidate paths.
  Red indicates outline review on E06, E12, E17, E18, E36, E38, E39, E40,
  E43, E44, E46, E61 and E62. Hide Buildings in the Outliner to see obscured
  segments. No path has been rerouted. All accessibility checks remain pending.
- **Destination_Markers and Junction_Markers.** 25 destination markers
  (gold Main Entrance, navy other destinations) and 24 small junction diamonds
  have origins at the navigation nodes. Marker sizes have no physical meaning.
- **Ground and Preview.** The flat backdrop is illustrative and does not
  indicate campus boundaries or terrain. The camera is orthographic.
  Architectural_Details and Landscape are intentionally empty.

### Data and credits

See [E-9 data sources](../data/campuses/e9/data_sources.md) for Member 2's
walking network, field checks and source methodology. Reference maps guide
visual review only. Footprints adapted from [© OpenStreetMap contributors,
ODbL 1.0](https://www.openstreetmap.org/copyright). Individual ways are linked
in [the building register](../data/campuses/e9/building_dimensions.csv).
Heights are 2023 satellite estimates from [Google Research, Open Buildings
2.5D Temporal V1](https://sites.research.google/gr/open-buildings/temporal),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with modified
Copernicus Sentinel-2 data. Extrusion uses one estimate per outline.
Entrances, floors and actual building heights remain unverified.

## AI assistance disclosure

OpenAI Codex assisted with repository analysis, implementation of the Streamlit
interface and comparison dashboard, trace validation, diagnostic plotting,
reference review, Blender scene generation, mesh validation, preliminary
rendering, integration with team modules, test design, test execution and
documentation. The route algorithms, campus records and graph renderer come
from the existing team repository. AI assistance does not establish field
accuracy or accessibility.
