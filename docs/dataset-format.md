# Campus dataset format (version 1)

`core/data_loader.py` is the executable format validator. Run the CLI
after editing data. Invalid files are rejected before graph construction.

## Two campuses

`data/campuses.json` lists IDs and relative paths. Each file is a separate graph
with its own coordinate origin. A node or edge cannot reference another campus.
The future UI selects the campus first, then its start/destination. Do not pool
the campuses to inflate connection counts or join them with invented walkways.
An inter-campus transport planner would be a separate future feature.

## Top-level fields

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer `1` |
| `campus_id` | Stable campus ID, matching the catalog |
| `name` | Display name |
| `status` | `template`, `synthetic`, or `collected` |
| `notes` | Nonempty description of scope and limitations |
| `coordinate_system` | Exactly `{"type":"local_cartesian","units":"metres"}` |
| `sources` | Provenance records |
| `nodes` | Walkable destinations, entrances and junctions |
| `edges` | Unique undirected walking connections |
| `buildings` | Visual footprints, separate from navigation nodes |
| `queries` | Fixed benchmark start/goal pairs |

All five arrays are required, but may be empty while collecting data. Each
record has a unique nonempty `id` within its array. IDs must remain stable after
code, queries or reports begin referencing them. Additional descriptive fields
are allowed; the loader preserves them.

## Sources

Each source needs `id`, `citation`, `method`, and `collected_on` (use ISO date text,
for example `2026-12-14`). Use an actual map reference/URL or observation citation,
and explain how coordinates and distances were measured. Record uncertainty or
measurement limitations in extra `notes` fields. A source citation is evidence
of provenance, not proof that a location or walkway is accurate.

Every node, edge and building must have a nonempty `source_ids` array referring
to known sources. Do not copy the synthetic example's provenance into real data.

## Nodes

Required fields: `id`, `name`, `kind`, `position_m: [x, y]`, `source_ids`.

Suggested kinds: `gate`, `entrance`, `junction`, `parking`, `stairs`, `ramp`,
`lab`, `classroom`. These are descriptive strings, not a fixed enum. Use
`building_id` as an optional visual association. Building entrances and path
junctions are separate nodes when that reflects the actual walking network.

Choose a documented origin and axis direction for each campus (prefer x east,
y north). Convert geographic coordinates into local metre coordinates before
storage; do not put latitude/longitude degrees or image pixels in `position_m`.
Nodes may additionally specify finite `elevation_m` (default zero) and integer
`floor`. The backend uses `(x, y, elevation_m)` for heuristic validation and A*.
Floor numbers alone do not imply connections; stairs/ramps/elevators require
explicit measured edges. The current prototype renderer remains planar and must
be extended by Member 4 before demonstrating real multi-floor navigation.

## Edges

Required fields:

| Field | Meaning |
| --- | --- |
| `id`, `name` | Stable ID and user-facing walkway name |
| `from`, `to` | Distinct node IDs from this campus |
| `distance_m` | Positive, finite approximate walking length in metres |
| `stairs` | Boolean; whether traversing this edge requires stairs |
| `accessibility` | `unknown`, `verified_step_free`, or `not_step_free` |
| `source_ids` | Known provenance references |

Edges are bidirectional; store each unordered pair once. The loader generates
both adjacency entries. Self-loops and parallel edges are rejected. Model two
different walkways between the same places using their real intermediate
junction nodes instead. `stairs: true` cannot be `verified_step_free`.

Walking distance must be at least Euclidean endpoint distance. This guarantees
that straight-line distance is a lower bound on any route for the future A*
heuristic. Correct inconsistent coordinates or measurements rather than silently
changing real distances to pass validation.

Closures are runtime edge-ID sets, not permanent edits. Blocking an edge removes
both directions. Avoid-stairs mode removes stair edges; `unknown` paths remain
available, so this filter is not a certified accessible-routing mode. The
optional require_step_free backend policy excludes stairs plus unknown and
not_step_free edges. This is a filter on declarations, not physical verification.
See [accessibility and replanning](accessibility-replanning.md).

## Buildings and 3D

Required: `id`, `name`, `footprint_m` (at least three polygon vertices, each
`[x,y]`), positive `height_m`, and `source_ids`. Use ordered, non-self-intersecting
vertices without repeating the first point. The validator checks finite points
and nonzero area; polygon intersections and walkway/building collisions still
need visual review. Heights may be approximate if clearly documented.

The renderer will extrude these footprints. Search will use nodes and edges,
not mesh geometry. This allows 2D and 3D to show the same route.

Optional `color` and `roof_color` fields accept `#RRGGBB` material colors. The
synthetic academic block uses terracotta, the cafeteria warm sandstone, and the
library blue-grey, with contrasting roof materials. A procedural entrance frame
marks gate nodes; its approximate dimensions are illustrative.

## Optional scenery

`scenery` is an optional object containing three required arrays when present:
`surfaces`, `trees`, and `cars`. Each record has a unique `id` within its array
and `source_ids`, just like buildings. Omitting scenery still renders buildings
and graph-based walking surfaces. All supplied demo scenery is synthetic.

- Surfaces have `kind` (`road`, `parking`, `soil`, `garden`, `paving`) and
  `footprint_m`: four ordered corners forming a convex quadrilateral. Axis-aligned
  rectangles are recommended; automatic parking stripes and road markings use
  their bounding rectangles.
- Trees have `position_m: [x, y]` and render as low-poly decorative trees.
- Cars have `position_m: [x, y]` and a `color` in `#RRGGBB` notation. The renderer
  uses a fixed approximate vehicle size, aligned along the local y direction.

Scenery does not change search or authorize crossing a road/garden/parking area.
To make a route traversable, add measured nodes and explicit walking edges.
Avoid overlaps when replacing the sketch: the validator checks individual
coordinates and polygons, not collisions between separate objects.

Windows and parapets are generated along each building's polygon edges. Building
dimension tooltips describe x/y footprint bounds and height, not a surveyed floor
plan. Internals, floors and room-level routing are not modeled.

## Queries

Required: `id`, `start`, `goal`. Both endpoints must exist in this campus.
Optional `notes` can describe why a pair was selected. Include short, long,
alternative-route and fewest-hops-versus-shortest-distance cases. Use additional
closure/stairs scenarios during evaluation. At least 10 meaningful pairs are
needed for a completed campus; repeating the same pair does not add coverage.

## Collection workflow

1. Start with E-9 and choose a local coordinate frame. Record the frame in notes.
2. List public locations and meaningful walkway junctions with stable IDs.
3. Measure coordinates and walking lengths from sources and field observations.
4. Verify connections, stairs and entrances; exclude sensitive locations.
5. Run validation; inspect connectivity and review the layout visually once the
   renderer is ready. Do not connect isolated locations with invented edges.
6. Add optional building geometry and ten varied benchmark queries.
7. Mark `collected` only after reviewing the data and its provenance.
8. Repeat independently for H-11. Keep the primary campus submission complete
   even if secondary-campus collection takes longer than expected.

`data/examples/synthetic_demo.json` is a complete small syntax example with six
nodes, seven walkways, three footprints and one query. All of its geometry is
invented, and it intentionally fails assignment-readiness checks.

## CSV input

The same Campus contract can be loaded from a directory containing metadata.json,
locations.csv, connections.csv and test_queries.csv. `load_campus(directory)` and
`load_csv_campus(directory)` normalize and validate that bundle. Existing JSON
files and catalogs remain compatible; catalog file entries may also reference
bundle directories. See [CSV datasets](csv-datasets.md) for column definitions,
source defaults, generated IDs, coordinate modes and row-level errors.

## Coordinate and model audit

Optional `origin` contains numeric latitude/longitude for the shared graph frame.
Optional `model_alignment` declares scale, Z rotation, translation and independent
control-point anchors. `connection_type` may label walkway/stairs/ramp/elevator
edges and must agree with the stairs flag. Use the quality audit for coordinate
reference residuals, model alignment, floor transitions and connectivity; these
checks are additional to structural loading. See
[coordinate alignment](coordinate-alignment.md) for definitions and examples.
