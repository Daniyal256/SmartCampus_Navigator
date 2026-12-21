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

## Level 2 campus model (Phases 4C and 4D)

[Open the editable model](../blender/e9_campus.blend) or inspect the
[overview](renders/level2/overview.png), [north-up plan](renders/level2/plan.png),
[LTC and IAA](renders/level2/ltc-iaa.png) and [central and western campus](renders/level2/central-west.png).
The [Phase 4B overview](renders/overview.png) remains available.
The [earlier massing study](e9-isometric.png) is retained for comparison. This simulation uses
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
& $blender --background --factory-startup --python-exit-code 1 blender/e9_campus.blend --python blender/export_mesh.py
& $blender --background --factory-startup --python-exit-code 1 blender/e9_campus.blend --python blender/views.py
.\.venv\Scripts\python.exe -m pytest tests/test_campus_exports.py -q
```

Run each command separately and check for a successful exit before proceeding.
The export script bakes geometry in its own background process without saving
changes to the BLEND. The optional views command renders four 2240 × 1400
Cycles images. Repeatability checks compare objects, coordinates, topology,
materials, UVs and hashes of 35 packed images. Blender binary headers can vary.
Use Material Preview or Rendered shading for textures and foliage transparency.
Solid shading shows the underlying card geometry. Packed maps are embedded in
the editable file. The source maps under `blender/materials/` are needed for
regeneration, which runs offline using Blender's bundled NumPy.

### Reading the model

One Blender unit is one metre. X points east, Y north and Z up. N01 remains
at (0, 0, 0), corresponding to 33.713734° N, 73.026449° E. The local CSV
coordinates are already projected. There is no recentering, geographic
reprojection or calibrated model transform. Validation allows 0.00004 m
for Blender's single-precision storage. No independent field anchors exist.

- **Buildings and Labels.** B02, B07, B09, B10, B15, B16, B17, B21 and B22
  use metadata polygons checked against building_dimensions.csv. Triangulated
  roofs and bases retain concave corners. Twelve other sites use their existing
  node markers only. Select an object to read its custom properties. Labels
  and Label_Plates are camera-oriented annotations. Hide both while orbiting.
  The plan shows 25 names. Angled views prioritize buildings and the gate.
- **Walking_Paths.** E01–E62 are editable poly curves with 222 ordered points
  at Z = 0. A shared profile in Reference_Geometry draws a nominal 2 m wide,
  0.04 m thick surface for visibility. Neither dimension is surveyed.
  Graph weights are preserved separately. Enable the Review_Flags collection
  in the Outliner (monitor toggle) for red overlays on E06, E12, E17, E18,
  E36, E38, E39, E40, E43, E44, E46, E61 and E62. Hide Buildings and
  Architectural_Details to inspect obscured segments. No path has been rerouted.
  All accessibility checks remain pending.
- **Destination_Markers and Junction_Markers.** 25 destination markers
  (gold entrance, blue parking, orange sport, navy other sites) and 24 junction diamonds
  have origins at the navigation nodes. Marker sizes have no physical meaning.
- **Ground and Preview.** The flat backdrop is illustrative and does not
  indicate campus boundaries or terrain. The camera is orthographic.
  The pale paving follows the original centerlines. The green base extends
  beyond the network hull for context and implies no surveyed site boundary.

### Architectural and landscape assumptions

`site_details.py` walks each oriented polygon edge and uses its tangent,
outward normal and length to space window panels, reveals, trim, piers and
chamfered roof edges. All detail meshes are separate from the base solids.
One usable edge near each provisional pin receives an illustrative entry accent.
Neither the door position nor the number of window bands establishes a real
entrance or floor count. Materials use warm plaster, pale stone, muted brick,
sandstone, blue-grey glazing, slate trim and grey roofs.

| Building | Illustrative treatment |
|---|---|
| LTC | Recessed-looking bays, brick blades with inset strips, deep sills following irregular walls |
| FMC | Alternating curtain glass and framed windows, bronze piers and projecting slab edges |
| NCSA | Narrower punched openings with dark trim and sandstone courses |
| IAA | Continuous blue glass behind closely spaced mullions and curved runs of white slab edges |
| B Block | Paired brick bays with projecting stone courses |
| A Block | Horizontal dark spandrel bands, wide glazing and sandstone divisions |
| Admin | Low horizontal bands, sheltered entrance and Air University sign |
| C Block | Repeated brick divisions with deep white frames on light stone |
| Masjid | Tall screened openings and bronze cornice strips, existing roof envelope only |

The sketches suggest open areas and sports and parking locations, but do
not establish planting plans. A seeded layout places 86 trees and
12 rounded garden patches in clear spaces. Clearance discs are checked
against polygon interiors, edges and trace segments before placement.
The tree and lawn meshes are batched separately. Landscaping, surface widths,
colors, marker dimensions and architectural elements are illustrative.
Branches are tapered, with irregular overlapping leaf sprays, tiered conifers,
flowering ornamentals and short hedge runs. Two batched environment meshes
combine vegetation and garden furnishings. Benches, small lights, parking
stripes, entrance signage and borders are contextual symbols. The baked
aprons and path edging are colour cues, not route data or surveyed boundaries.

### Visual references and materials

The numbered sketch, hand map and connections map in `references/` establish
facility relationships. The [Air University orientation booklet](https://au.edu.pk/AU_Documents/Orientation_Booklet_fall2022.pdf)
and [campus location](https://webdata.au.edu.pk/Pages/About/visit_au.aspx)
are contextual references. A [public exterior photo](https://susheelk3.github.io/Index/images/admin_block.jpg)
hosted by [susheelk3](https://susheelk3.github.io/Index/) shows cream walls,
columns, lawn and university lettering. Its photographer and building ID
could not be independently established. It was inspected for broad visual
context only, never redistributed or used as a texture. None of the individual
facades is a photographically verified reconstruction.

The [asset manifest](../blender/materials/manifest.json) lists file URLs,
authors and licensing for all 19 source files. [Poly Haven assets are CC0](https://polyhaven.com/license)
and permit adaptation and redistribution without mandatory credit. This
applies to their asset files only. The campus data credits below remain separate.

| Asset | Artist | Use |
|---|---|---|
| Red Brick 03 | Rob Tuytel | Brick walls and entrance |
| Concrete Wall 004 | Dario Barresi, Charlotte Baglioni | Plaster, stone and sandstone tints |
| Pavement 02 | Dario Barresi, Charlotte Baglioni | Pedestrian paving |
| Asphalt 02 | Rob Tuytel | Parking, weathered roof bases |
| Aerial Grass Rock | Rob Tuytel | Multi-scale ground and lawn tinting |
| Tree Small 02 | Rico Cilliers | Branch colour, leaf colour and alpha atlas only |
| Kloofendal 48d Partly Cloudy (Pure Sky) | Greg Zaal, Jarod Guest | Blender environment lighting |

`surfaces.py` uses planar or face-tangent metric UVs. Paving repeats at about
2.15 m, brick at 1.35 m, stone at 2.5–3.3 m. A 2048 × 1280 ground bake uses
distance to source segments and wall edges. Roof seams, weathering, flashing
and perimeter shading are baked per polygon, preserving the height envelope.
The 1K source maps are packed directly or resampled to 512 px for repeated
surface channels. Roughness uses the green channel. Normal maps use OpenGL
tangent space. Metal and tinted, reflective opaque glass use Principled
parameters. The sky HDRI, directional sun and AgX are Blender presentation
settings. Supply separate environment lighting in Three.js.

### Portable and browser exports

[GLB](../blender/e9_campus.glb) is glTF 2.0 with metre units. Blender maps
local (x, y, z) to glTF (x, z, −y), with Y up. To recover the local frame,
use (X, −Z, Y) on glTF points. The 20,496,484-byte GLB has 132 mesh nodes,
99,107 triangles, 248 material primitives, 197,626 primitive position entries
and 34 embedded images. Normals, UV seams and material boundaries split vertices.

[Mesh JSON](../blender/e9_campus_mesh.json) schema version 1 uses 132 meshes,
113,744 within-mesh unique vertices and 99,107 triangles. It loads with
Python's standard json module. There is no runtime Blender dependency.

- `coordinates` preserves local XYZ metres with origin metadata. Do not apply
  the glTF transformation to the JSON. `provenance` records sources and limitations.
- `materials` maps 35 material names to approximate sRGB hex colors. `meshes` entries have
  stable `id`, `category`, world-space `vertices` rounded to six decimals,
  zero-based local triangle triples in `faces`, and one `face_materials` key
  per triangle. Use the three vertex columns as x/y/z and face columns as
  i/j/k for Mesh3d. Resolve the material keys to face colors.
- Categories are `building`, `facade`, `ground`, `landscape`, `path`,
  `destination` and `junction`. Apply transparency together to meshes sharing
  a `building_id`. Browser consumers can combine noninteractive layers by
  category, offsetting triangle indices by the preceding vertex count.
- Path records include the original ordered `centerline`, `graph_distance_m`
  and `outline_review`. The top-level `review_edges` lists all flagged IDs.
  Markers carry the original `position` and `node_id`. The 25 `labels` provide
  human-readable names, target IDs, node IDs and XYZ anchors separately.
  Neither export embeds text, lights, cameras, review overlays or a route.
  Dynamic highlighting and browser performance testing remain future work.

### Three.js handoff

Load the GLB with GLTFLoader, keeping its native Y-up orientation. Map a route
point (east, north, elevation) to (east, elevation, −north) once. N01 stays at
zero. Apply any rendering lift above the 0.04 m paving only to the overlay.
Never rescale graph distances. For picking, walk up from a hit primitive to
the named node with `userData.category`. Use `building_id` on both shell and
facade and clone shared materials before fading a single building. Path node
names are edge IDs. Use the active SearchResult for closures and routes, and
the JSON label anchors for independent text overlays. Labels in the GLB are
limited to physical signage; camera annotations are excluded.

The `Tree group` mesh can be toggled separately. Five foliage materials use
double-sided alpha MASK at 0.48 to avoid transparent sorting artifacts.
For older laptops cap pixel ratio, reduce shadows and toggle vegetation first.
The JSON retains colour and geometry but no PBR maps. Omit leaf cards in a
flat-colour viewer to avoid solid rectangles, or use the smaller Phase 4B
assets. The archived fallback is recoverable without changing branches:

```powershell
git archive --format=zip --output="$env:TEMP\e9-phase4b.zip" 03d4ad6 -- blender/e9_campus.blend blender/e9_campus.glb blender/e9_campus_mesh.json
```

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
reference review, Blender generation, procedural architecture and landscaping,
material and label design, CC0 asset selection, procedural texture baking,
branching vegetation, exports, geometry validation, Cycles rendering,
integration with team modules, test design, test execution and
documentation. The route algorithms, campus records and graph renderer come
from the existing team repository. AI assistance does not establish field
accuracy or accessibility.
