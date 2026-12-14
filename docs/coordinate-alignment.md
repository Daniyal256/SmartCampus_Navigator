# Coordinate alignment and real-data preparation

Chunk 5 provides explicit frame transforms and an audit for future measured data.
Everything demonstrated here is synthetic. Neither passing this audit nor matching
invented control points verifies a survey, a real building or a Blender model.
The existing JSON/CSV loaders and search interface remain compatible.

## Frames and ownership

The graph frame is local metres: x east, y north, z elevation. Member 2 must
record a shared geographic origin, measurement dates, estimates and sources.
`origin.latitude/longitude` is validated for both JSON and CSV. Latitude/longitude
references can be checked against the local x/y values using the existing
campus-scale equirectangular projection. This is not a city-scale projection.

Member 4 should export a metre-scaled Z-up Blender model and document its axes.
`ModelAlignment` maps graph coordinates to model coordinates using:

1. Uniform positive scale.
2. Rotation about Z, counterclockwise in the x/y plane.
3. Three-dimensional translation in model units.

ModelAlignment does not edit mesh vertices, estimate parameters, guess a model's
units, change graph positions or adjust edge weights. It assumes both frames
are Z-up, so an exporter using Y-up needs an explicit axis conversion before
using this helper. The prototype UI still draws its original planar synthetic
map; this chunk does not claim real floor-aware or GLB rendering.

## Model metadata and control points

Optional metadata on a campus JSON or CSV metadata.json:

```json
{
  "model_alignment": {
    "scale": 1,
    "rotation_deg": 90,
    "translation": [100, 200, 2],
    "anchors": [
      {"node_id": "gate", "model_position": [100, 200, 2]},
      {"node_id": "entrance", "model_position": [100, 240, 2]},
      {"node_id": "lab_upper", "model_position": [90, 245, 5.5]}
    ]
  }
}
```

These are invented anchors for the supplied fixture. Replace them with independently
identified graph/model landmarks when real geometry is available. Three or more
non-collinear horizontal points check horizontal coverage; different elevations
help test the vertical axis. Unknown anchor nodes and excessive residuals are
errors. Missing/sparse anchors produce warnings, not proof of alignment. A non-unit
scale produces a unit-review warning. Model residuals and alignment tolerance use
model units; use scale=1 and metre-normalized geometry for metre-based residuals.

```python
from core.alignment import ModelAlignment
from core.coordinates import node_position
from core.data_loader import load_campus

campus = load_campus('data/examples/synthetic_alignment.json')
transform = ModelAlignment.from_metadata(campus.data['model_alignment'])
position = node_position(campus.nodes['lab_upper'])
model_position = transform.to_model(position)
assert model_position == (90, 245, 5.5)
local_again = transform.to_local(model_position)
assert all(abs(a - b) < 1e-9 for a, b in zip(local_again, position))
```

Use this same transform for route nodes and the independently calibrated mesh
frame. Never modify the search graph just to make an overlay appear aligned.

## Floor and connection checks

Nodes keep `position_m: [x, y]`, optional `elevation_m` and integer `floor`.
Nonzero floors need an explicit elevation. Floor labels alone cannot determine
height or create a vertical connection.

Edges may declare `connection_type`: `walkway`, `stairs`, `ramp`, or `elevator`.
The CSV adapter accepts the same optional column. A declared stairs connection
must have `stairs=true`; the other types require `stairs=false`. Older edges
without a type remain valid and infer stairs/walkway for auditing. Stair filtering
continues to use the stairs boolean and does not certify wheelchair accessibility.

For nodes in the same building (or both without building IDs), different floor
labels require a measured elevation change and an explicit stairs/ramp/elevator
connection. Different building IDs are not treated as a single floor system:
bridges or uneven terrain require human review. Building interiors, elevator
availability, ramp gradients and collision checks are not modeled by this audit.

## Run the audit

```sh
python -m cli --dataset data/examples/synthetic_alignment.json --audit
python -m cli --dataset data/examples/synthetic_alignment.json --audit --require-ready
python -m cli --dataset data/examples/synthetic_csv --audit
```

The command emits a JSON list, one report per campus. `--audit` is a validation
operation and cannot be combined with start/goal routing arguments.

- Exit 0: no audit errors. Warnings and unmet assignment minimums may still exist.
- Exit 1: audit errors, or unmet minimums when `--require-ready` is requested.
- Exit 2: loading/schema errors, invalid options or invalid tolerances.

The alignment fixture passes quality checks with a synthetic-data warning, but
`--require-ready` exits 1: it has nine locations, ten connections and two queries,
and is not collected real data. Existing JSON/CSV examples remain loadable and
report missing alignment checks as warnings rather than inventing control points.

Default geographic residual tolerance is **1 metre**. Default anchor tolerance
is **0.25 model units**. Both can be explicitly changed with
`--coordinate-tolerance-m` and `--alignment-tolerance`; finite nonnegative values
are allowed. These are configurable checking thresholds, not measured accuracy
claims. Document the chosen thresholds and measurement uncertainty for real data.

```python
from core.data_loader import load_campus
from core.validation import audit_campus

campus = load_campus('data/examples/synthetic_alignment.json')
report = audit_campus(campus, coordinate_tolerance_m=1.0, alignment_tolerance=0.25)
assert report.passes_checks
assert report.readiness_issues  # Not submission-ready or real-data verified.
payload = report.to_dict()
```

## Diagnostics and limitations

Reports include severity, stable code, message and optional entity ID. They check:

- Common schema, units, source references and 3D edge-distance lower bounds.
- Origin validity and local/geographic reference residuals.
- Graph-to-model anchor residuals and control-point coverage.
- Missing elevations and undeclared or inconsistent floor transitions.
- Disconnected unfiltered graphs and unreachable query pairs.
- Exact coincident 3D nodes as a review warning (distinct floors can share x/y).

`statistics` contains counts and maximum residuals. `readiness_issues` separately
lists missing assignment counts, connectivity and collected status. The audit
never silently repairs positions, inserts paths, scales distances, certifies
accessibility or marks source measurements as trustworthy.

## Synthetic rehearsal and real-data checklist

The new fixture is deliberately outside the UI catalog. It combines generated
geographic references, three model anchors, and two floors linked by stairs and
a ramp. For ground-lab to upper-lab, weighted search finds 28 m via stairs and
30 m with stair avoidance. The long ramp connection is schematic, not a model
of a surveyed ramp; Member 2 must preserve actual bends and dimensions later.

Before replacing synthetic data:

1. Member 2 confirms origin, axes, elevation datum, IDs and measurement sources.
2. Check coordinates and edge lengths in the same metric frame; investigate
   distance-bound failures instead of clamping weights to pass validation.
3. Confirm floor transitions and genuine alternate walking routes on campus.
4. Member 4 supplies independent mesh landmarks, model units and axis conversion.
5. Run the audit, investigate errors and review every warning. Record tolerances.
6. Members 1/3 verify real query routes and weighted optimal costs; Member 4
   visually checks overlays against the model. Human review remains required.

Run `python -m pytest tests/test_alignment.py -q` for the new checks. This chunk
does not replace Member 3's benchmark methodology or Member 4's modeling work.
