# E-9 route planner

## Interactive 3D campus

Use Python 3.12 and run the following from the repository root in PowerShell.
For an existing environment skip creation and install only if dependencies are missing.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test,eval,ui]"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The planner defaults to the [3D campus](screenshots/phase5/campus.png).
Use the sidebar or click a visible label and choose **Set start** or
**Set destination**. Labels can hide at small scales to avoid overlap.
Zoom in or use the sidebar to reach a hidden destination. Drag to orbit,
right-drag to pan and scroll to zoom. **Top view** puts north at the top.
**Fit route** follows changes to the active route until the camera is
moved manually. **Reset** restores the full isometric campus. Toggle labels,
junctions or [building transparency](screenshots/phase5/layers.png) independently.
Fullscreen uses the browser's fullscreen API and may require site permission.

### Route and model flow

1. Streamlit calls the Python navigation agent with the chosen policy,
   algorithm and closures. Both map modes use the same result object.
2. [viewer_3d.py](../frontend/viewer_3d.py) assembles the ordered trace
   with `route_polyline`, including reversed edges, and sends the selected
   endpoints, blocked polylines, edge IDs, overlap warnings and backend cost.
   One metre stays one metre. East, north, up becomes east, up, minus north
   exactly once. N01 remains the origin. GLB vertices already use this frame.
3. A keyed Streamlit component receives small JSON messages. Streamlit
   caches a temporary public folder containing only the viewer HTML, bundle,
   Three.js license and a copy of `blender/e9_campus.glb`. The model travels
   through a versioned local HTTP request, outside the widget messages.
   On localhost or HTTPS, the viewer stores the parsed file's original bytes
   in browser Cache Storage under a versioned model URL. A successful
   replacement removes the older version. When storage is unavailable,
   returning from another view may download the model again.
4. [viewer.js](../frontend/viewer/viewer.js) uses Three.js GLTFLoader,
   OrbitControls and an orthographic camera. Each rerun replaces only
   the overlays and endpoint pins. It disposes of old line buffers and
   materials. A manual camera pose stays in place. Leaving the viewer
   unmounts the component and returning builds a new scene and resets the camera.
   Rendering is demand-driven, shadows are static and pixel ratio is capped at 1.5.
5. Green S and red G mark the routing pins. A combined marker replaces
   the line for a stationary route. Unreachable requests keep the endpoints
   and remove the route. Dashed red lines and crosses indicate closures.
   The blue line is drawn over the scene for legibility. The 13 outline
   conflicts remain flagged, and a warning identifies affected route edges.
   The display overlay does not establish a physical passage through buildings.

Try [E63 open](screenshots/phase5/e63.png) and [E63 closed](screenshots/phase5/detour.png).
On A* from N19 to N21 expect 57.544 m and 108.679 m respectively.
Reopen the link and try strict step-free routing. No verified route is available.

### Dependencies, browser checks and troubleshooting

Use a current WebGL 2 browser with hardware acceleration enabled. If the map
fails, switch to **2D graph** to continue with the same request. Check
browser graphics support, available GPU memory, permission to write the
system temporary directory and local access to Streamlit's component URLs.
Check that the 26,906,348-byte GLB and `frontend/viewer/public/` files
are intact. Restart Streamlit and hard-refresh after changing viewer assets.
Geometry is shared across views, but the lighting and reflections in WebGL
differ from Blender Cycles. Cold startup depends on the browser and hardware.

The bundled viewer includes Three.js 0.180.0 and its addons under the
[MIT license](../frontend/viewer/public/THREE-LICENSE.txt). It loads local
assets with no CDN dependency. The existing OpenStreetMap, height and
Poly Haven credits below still apply. No Blender or npm install is required
to run a checkout with the bundled files.

For development only, install Node.js with npm. The lockfile pins the
dependencies, including esbuild 0.25.11 and Playwright Core 1.56.1.
Run these commands in another terminal while the app is running.

```powershell
Set-Location frontend/viewer
npm.cmd ci --ignore-scripts
npm.cmd run build
$env:E9_URL = "http://127.0.0.1:8501"
npm.cmd run test:browser
```

The browser check launches installed Chrome in an isolated headless session,
allows software WebGL and writes four captures under `docs/screenshots/phase5/`.
Set `E9_BROWSER` to `msedge` to target installed Edge. Change `E9_URL` if
Streamlit selected another port. Keep the bundled JS in sync with the source.

## How the planner works

The sidebar stores node IDs, algorithm, policy and closures in Streamlit
widget state. Each rerun loads the small E-9 CSV bundle and calls
`NavigationAgent.plan` once. Its immutable `SearchResult` feeds the metrics,
ordered steps, the 3D map or Member 3's `draw_route`. No prior result is stored.
Streamlit reruns trigger a new search. Camera and layer controls stay in the browser.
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
All scenarios uses the saved means. Selecting a query shows its five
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

## E-9 campus model and final visual refinement

[Open the editable model](../blender/e9_campus.blend) or review the current
[plan](renders/final-refinement/plan-corrected.png) and [C Block and futsal area](renders/final-refinement/c-block-corrected.png).
Checkpoint `98d951c19546bfff08882f641fcf795b90443660` preserves the approved architecture and
the pre-E63 [overview](renders/final-refinement/overview.png), [plan](renders/final-refinement/plan.png),
[Masjid](renders/final-refinement/masjid.png) and [C Block](renders/final-refinement/c-block.png).
Checkpoint `a4e283928dee65a2eaab8c6317e3070375d54333` preserves the Phase 4E model and its earlier Cycles renders
[overview](renders/phase4e/overview.png), [north-up plan with all 25 destinations](renders/phase4e/plan.png),
[LTC and IAA](renders/phase4e/ltc-iaa.png), [central and western campus](renders/phase4e/central-west.png)
and [facilities](renders/phase4e/facilities.png).
The previous Level 2 fallback is commit `2803140d473693834eed6ca3e3516b146ac713b7` with its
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
.\.venv\Scripts\python.exe -m pytest tests/test_campus_exports.py tests/test_phase4e.py -q
```

Run each command separately and check for a successful exit before proceeding.
The export script bakes geometry in its own background process without saving
changes to the BLEND. The optional views command renders the two corrected 2240 × 1400
Cycles images. Repeatability checks compare objects, coordinates, topology,
materials, UVs and hashes of 43 packed images. Blender binary headers can vary.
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
  roofs and bases retain concave corners. The separate Facilities collection
  contains 16 independently removable additions. Select an object to read its custom properties. Labels
  and Label_Plates are camera-oriented annotations. Hide both while orbiting.
  The saved camera opens on the plan. Short stems link offset captions to
  their projected anchors. Angled views select labels for the subject.
- **Walking_Paths.** E01–E63 are editable poly curves with 228 ordered points
  at Z = 0. The drawn width is 2 m. The standard display surface is 0.04 m
  thick. E63 uses a 0.044 m profile to avoid overlapping coplanar faces at E56.
  This 4 mm rendering offset carries no terrain or accessibility information.
  Graph weights are preserved separately. Enable the Review_Flags collection
  in the Outliner (monitor toggle) for red overlays on E06, E12, E17, E18,
  E36, E38, E39, E40, E43, E44, E46, E61 and E62. Hide Buildings and
  Architectural_Details to inspect obscured segments. No path has been rerouted.
  All accessibility checks remain pending.
- **Destination_Markers and Junction_Markers.** 25 destination discs and 24
  junction diamonds retain navigation origins. The 16 pins with replacement
  facilities are hidden. `marker_only` on a Blender marker describes missing
  source footprint geometry in the register. Check Facilities for visual extras.
- **Ground and Preview.** The flat backdrop is illustrative and does not
  indicate campus boundaries or terrain. The camera is orthographic.
  The pale paving follows the original centerlines. The green base extends
  beyond the network hull for context and implies no surveyed site boundary.

### Reference alignment and destination inventory

Treat this as an unverified E-9 simulation. The CSV routing positions, traced
connections, costs and existing nine footprints take priority. The reference
images show the same campus from different directions. Follow the sequence
from N01 to the irregular LTC complex and rounded IAA, then toward Admin,
A and B Blocks, C Block and the Masjid. This identifies relationships across
views without assigning metres to image pixels. No screenshot was rectified,
traced into a footprint, packed into the model or copied into the renders.

| Local file in `references/` | Role |
|---|---|
| AU Campus Connections Map.png | Check connections and landmark order against the routing bundle |
| AU Walking Network.xlsx | Compare original location pins with approach nodes and trace segments |
| AU Numbered Sketch.png | Identify destinations by number and infer shared uses and relative placement |
| Satellite Reference.jpeg | Local Google Maps visual review of vegetation groups, open areas and roof patterns only. Keep outside distribution |
| AU Map.jpeg | Hand-drawn context for the entrance, connected LTC outline and other open spaces |

The workbook's supplied geographic pins can differ from route endpoints.
Converting them with the project's local origin helps identify a plausible
neighbourhood. For example the N08 supplied pin is near (−192, 45) and its
approach node is near (−180, 30). The illustrative shop centre is (−191, 43).
None of these distinctions requires changing the graph.

[Visual geometry manifest](../blender/visual_geometry.json) is generated with
the BLEND by [facility_plan.py](../blender/facility_plan.py). It records
source evidence, confidence, limitations, orientation, visual anchors and
navigation coordinates per destination. B codes below refer to existing
polygons. Their register spans are approximate and heights are 2023 estimates.
F codes identify visual features only. All new envelopes, rotations and
heights are low-confidence design choices sized to fit available space. A
dash means the facility has no separate building height or envelope.

| ID | Destination | Representation | Plan span in m | Height in m |
|---|---|---|---:|---:|
| N01 | Main Entrance | F01 signed public gateway | 14 × 2.4 | 5.8 |
| N02 | LTC Building | B02 connected building | 67.9 × 54.1 | 12 |
| N03 | Central Library | F03 plaque and south B02 label | — | — |
| N04 | Main Cafe | F04 plaque and north B02 label | — | — |
| N05 | AU Auditorium | F05 plaque and west B02 label | — | — |
| N06 | AU Bike Parking | F06 striped bays and motorcycles | 29 × 11 | — |
| N07 | FMC | B07 building | 47.4 × 43.5 | 20 |
| N08 | AU Photoshop | F08 shop | 7 × 5 | 4.9 |
| N09 | NCSA | B09 building | 36.1 × 32.8 | 8 |
| N10 | IAA | B10 building | 43.8 × 40.4 | 23.5 |
| N11 | AU Arena | F11 terracotta activity pad | 9 × 6 | — |
| N12 | Mini Block | F12 brick block | 11 × 9 | 8.4 |
| N13 | Hall I | F13 provisional pavilion | 8 × 5.5 | 5.2 |
| N14 | Common Room | F14 provisional pavilion | 8 × 5.5 | 5.2 |
| N15 | B Block | B15 building | 47.2 × 30.9 | 11 |
| N16 | A Block | B16 building | 47.2 × 33.9 | 12 |
| N17 | Admin Block | B17 building | 39.8 × 17.4 | 7.5 |
| N18 | Cafe | F18 glazed cafe shell | 18 × 12 | 6 |
| N19 | Futsal Ground | F19 striped pitch, linework and goals | 30 × 16 | — |
| N20 | Sports Complex 1 | F20 green recreation surface | 25 × 16 | — |
| N21 | C Block | B21 building | 35.2 × 26.1 | 21.5 |
| N22 | Masjid | B22 building | 36.1 × 28.7 | 19.5 |
| N23 | Sports Complex 2 | F23 grass recreation surface | 28 × 16 | — |
| N24 | Tuck Shop | F24 kiosk | 9 × 5 | 4.9 |
| N25 | Parking | F25 marked asphalt and cars | 25 × 16 | — |

The LTC association follows the connected sketch and register review note.
The three signs distinguish uses without assigning indoor routes, doors or
floors. Six separate small shells bring the visual building count from 9 to
15. Confirm their independence on site, particularly whether Hall I and
Common Room share premises and whether the Cafe is enclosed. The type of
arena, other sports, vehicle counts, parking capacities, field dimensions
and exact lot limits remain unknown. Only N19 has sport-specific markings.

`check_layout` tests every segment against rotated envelopes including a
1.02 m path half-width allowance and another 1.4 m for shell trim. It also
checks original outlines and preceding estimates. N01's two piers are
checked individually because its lintel spans E01 above the walking plane.
The original 13 outline warnings remain. Some visual sites are set back
from navigation pins. Gaps do not establish new walkable links.

[facilities.py](../blender/facilities.py) generates the signs, entrance,
goals and simplified vehicles from primitives. These add no third-party
vehicle files or licensing dependencies. Blue solar-like arrays on B02,
B15 and B16 share a procedural pattern baked into roof maps. The image
suggests dark ordered patches. Their identity, counts and technical layout
are unconfirmed. This treatment adds no roof height or extra triangles.

### C Block and Futsal Ground review

The green circle in the local review screenshot `references/image.png`
spans two issues. The original pavement bevel wound its top faces downwards.
Reversing the profile makes the 2 m surfaces face up in Blender and the
exported triangles, retaining every path sample, profile size and graph
weight. The same pavement texture and scale are applied to all 63 paths.

E63 now joins N19 and N21 in both directions. E48 ends at N19. E56 from the
Masjid and E52 from the south approach meet at N21, the candidate C Block
access point. Blocking E63 restores N19 → N40 → N41 → N42 → N21
via E48, E49, E55 and E52 (108.679 m using stored costs). The 2D graph
and exported geometry retain this topology. N21 lies outside the footprint.
No surveyed connection from this pin to a door is available.

**On 21 December 2026 a campus user confirmed the link exists.** Its
estimated route skirts the north and west sides of the modelled pitch.
The local XY points in metres are
`N19 (−234.251353, −84.530500) → (−250, −83) → (−265, −86) → (−267, −99) → (−272, −104) → N21 (−276.419556, −108.348486)`.
Summing the five Euclidean segments gives an illustrative **57.544 m**.
Blender checks the projected triangles of the 2 m strip against the pitch,
vegetation, buildings, roof details and other facilities. The original
planting seed and input segments keep the approved landscaping unchanged.
E63 adds no new outline review flags. Verify distance, bends, stairs,
public access and step-free status in the field. The 2D graph shows the
edge schematically. The trace overlay and 3D exports preserve all six points.

With E63 open, BFS and the three weighted algorithms take one hop in
either direction. DFS follows adjacency order and takes 692.089 m from
N19 to N21 and 108.679 m in reverse. It bypasses E63 in both cases.
The strict step-free policy finds no verified route. The [benchmark
handoff](member3-evaluation.md) records the B04 result on the updated graph.

### Masjid and material treatment

No reliable public exterior photograph could be matched to this E-9 Masjid.
The double arcade, star inlays, paired columns, walnut-coloured doors, signage,
ivory finish and turquoise roof ornaments are design interpretations.
The original B22 polygon, 19.5 m base height and N22 pin are unchanged.
`Roof_Details` contains one independently switchable object owned by B22.
The dome rises 11.5 m above the roof to 31 m and the minaret rises 17 m
to 36.5 m, both including finials. All roof vertices lie inside the outline.
In the dedicated Masjid detail render only, foreground C Block is hidden
from the camera while casting shadows. The full model retains both buildings.

Red-brown and terracotta brick, ivory and warm stone, two blue glazing
finishes and varied roof tints distinguish building groups. These are
illustrative selections using the existing licensed materials. Grass blends
larger patches with small-scale texture. Cooler foliage and rose-toned
plantings sit under warmer sunlight, softer shadows and brighter sky fill.
The GLB carries material maps and surface properties. The viewer supplies lighting.

### Architectural and landscape assumptions

`site_details.py` walks each oriented polygon edge and uses its tangent,
outward normal and length to space window panels, reveals, trim, piers and
chamfered roof edges. The nine supported solids have separate detail meshes.
Each of the six provisional shells batches its own walls, roof and details.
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
| Masjid | Pointed arches, stars, teal frieze, ribbed dome and slender minaret |

The sketches suggest open areas and sports and parking locations, but do
not establish planting plans. A seeded layout clusters 98 trees of varying
height and crown diameter around open verges and reserves small planted
courtyards away from recreation and parking. Clearance discs are checked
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
1.68 m, brick at 1.62 m, stone at 2.5–3.3 m. A 2048 × 1344 ground bake uses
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
use (X, −Z, Y) on glTF points. The 26,906,348-byte GLB has 134 mesh nodes,
124,306 triangles, 318 material primitives, 256,853 primitive position entries
and 42 embedded images. Normals, UV seams and material boundaries split vertices.
The editable file contains 243 objects and takes 22,284,578 bytes. Phase 4E
used 23,045,884 GLB bytes and 107,928 triangles. Sizes describe this build.

[Mesh JSON](../blender/e9_campus_mesh.json) schema version 1 uses 134 meshes,
136,975 within-mesh unique vertices and 124,306 triangles in 7,792,081 bytes. It loads with
Python's standard json module. There is no runtime Blender dependency.

- `coordinates` preserves local XYZ metres with origin metadata. Do not apply
  the glTF transformation to the JSON. `provenance` records sources and limitations.
- `materials` maps 49 material names to approximate sRGB hex colors. `meshes` entries have
  stable `id`, `category`, world-space `vertices` rounded to six decimals,
  zero-based local triangle triples in `faces`, and one `face_materials` key
  per triangle. Use the three vertex columns as x/y/z and face columns as
  i/j/k for Mesh3d. Resolve the material keys to face colors.
- Categories are `building`, `facade`, `roof_detail`, `ground`, `landscape`, `path`,
  `destination` and `junction`. Apply transparency together to meshes sharing
  a `building_id`. Browser consumers can combine noninteractive layers by
  category, offsetting triangle indices by the preceding vertex count.
- Path records include the original ordered `centerline`, `graph_distance_m`
  and `outline_review`. The top-level `review_edges` lists all flagged IDs.
  Markers carry the original `position` and `node_id`. The 25 `labels` provide
  human-readable names, target IDs, node IDs and XYZ anchors separately.
  Neither export embeds text, lights, cameras, review overlays or a route.
  The interactive viewer adds its own route and labels at runtime.

### Three.js model conventions

Keep the `destination` category visible. The exporter substitutes each hidden
pin's facility geometry into the corresponding N node in its disposable scene.
Filter by `visibility_group` to replace only `pin` and `junction` with dynamic
markers. Retain `facility` and `signage`. Read `representation`, `display_name`,
`facility_id` and optional `building_id` on destination nodes. The inherited
`site` property references a source register row, which can lack an outline.
Use `navigation_xyz` for routing pins and `visual_anchor_xyz` for labels.
Both are local east, north, up triples even in glTF extras. Vertices already
include placement. Moving a facility mesh to the navigation pin would shift
it twice. The GLB asset extras describe units, axes and credits.

Load the GLB with GLTFLoader, keeping its native Y-up orientation. Map a route
point (east, north, elevation) to (east, elevation, −north) once. N01 stays at
zero. Apply any rendering lift above the 0.044 m maximum paving surface only to the overlay.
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
documentation. Phase 4E assistance included comparing the five local references,
choosing provisional site envelopes, implementing their geometry, reviewing
rendered previews and checking the rebuilt assets. Codex also assisted with
the illustrative Masjid design, material changes, pavement winding diagnosis,
the E63 alignment estimate, dataset correction, benchmark rerun and export
verification. Codex also assisted with the Three.js component, Python route
payload, dependency bundling, browser automation, screenshot review and
regression tests. The project member confirmed E63's existence.
The route algorithms, campus records and graph renderer come
from the existing team repository. AI assistance does not establish field
accuracy or accessibility.
