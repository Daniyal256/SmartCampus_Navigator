# Campus CSV bundle

Member 1's CSV adapter converts Member 2's tabular data into the same validated
Campus used by JSON, the navigation agent, evaluation code and the frontend.
No Pandas or plotting dependency is needed. The three CSV files and metadata
belong to one campus; do not mix E-9 and H-11 nodes in a bundle.

## Files and public API

```text
campus-folder/
  metadata.json
  locations.csv
  connections.csv
  test_queries.csv
```

```python
from core.data_loader import load_campus, load_csv_campus
from core.agent import NavigationAgent

campus = load_csv_campus('data/examples/synthetic_csv')
assert load_campus('data/examples/synthetic_csv').adjacency() == campus.adjacency()
result = NavigationAgent(campus).plan('gate', 'parking', algorithm='bidirectional')
assert result.distance_m == 160
```

`load_campus()` still accepts ordinary campus JSON files. For a directory it
loads this CSV bundle. Catalog `file` entries can point to a bundle directory,
relative to the catalog file, with the usual campus-ID matching check. The
existing catalog and UI continue to use their existing JSON data unchanged.

```sh
python -m cli --dataset data/examples/synthetic_csv
python -m cli --dataset data/examples/synthetic_csv --start gate --goal parking --algorithm all
```

These paths contain invented example data, not a measured campus or submission-
ready graph. The CSV example has six locations, seven connections and one query.
It preserves the JSON example's walking graph but intentionally omits scenery.

## Metadata and sources

`metadata.json` contains schema version, campus ID, name, status, notes and
source records as defined in [dataset-format.md](dataset-format.md). Do not put
`nodes`, `edges` or `queries` arrays in metadata: these come from the CSV files.
`coordinate_system` defaults to local Cartesian metres; other systems are rejected.
Optional building/scenery arrays can remain in metadata for renderer integration.

```json
{
  "schema_version": 1,
  "campus_id": "example",
  "name": "Illustrative campus",
  "status": "synthetic",
  "notes": "Invented example; replace with verified data and sources.",
  "csv_coordinates": "local",
  "default_source_ids": ["example_source"],
  "sources": [{
    "id": "example_source",
    "citation": "Original synthetic example, not campus measurements",
    "method": "Manually designed metric coordinates",
    "collected_on": "2026-12-14"
  }]
}
```

Locations and connections must resolve to known sources. Provide a `source_ids`
cell with semicolon-separated source IDs, or explicitly set `default_source_ids`
in metadata. A missing or blank source cell uses those declared defaults; the
loader never guesses a source. Duplicate/unknown/empty source references fail.
Source dates/citations describe provenance, not proof of measurement accuracy.

## Locations

Required local-mode columns: `node_id,name,x,y`.

| Column | Rules |
| --- | --- |
| `node_id` | Nonempty unique string; leading zeros preserved |
| `name` | Nonempty display name |
| `x`, `y` | Required finite metric coordinates in local mode |
| `z` | Optional finite elevation in metres, default zero |
| `floor` | Optional integer; nonzero floors require an explicit `z` |
| `kind` | Optional descriptive kind, default `location` |
| `latitude`, `longitude` | Paired optional references in local mode; both required in geographic mode |
| `source_ids` | Optional per-row source override, otherwise declared defaults |
| `notes`, `building_id` | Optional descriptive information preserved in normalized nodes |

Normalized nodes use `id`, `position_m: [x, y]`, `elevation_m`, optional `floor`
and provenance. Floor numbers never create edges or substitute for metric height.
Blank optional cells follow the rules above; required cells cannot be blank.

## Geographic mode

Set `csv_coordinates` to `geographic` and provide numeric `origin.latitude` and
`origin.longitude` in metadata. Required location columns become
`node_id,name,latitude,longitude`. `z`, floor and other optional columns still apply.

All geographic-mode rows need latitude/longitude. Leave any x/y cells blank so
there is one unambiguous input frame. The loader uses `geographic_to_local()` to
project into metres: x east, y north, z from the supplied elevation. Original
latitude/longitude and origin metadata are preserved. Polar coordinates are
unsupported; latitude must be strictly between -90 and 90, longitude within
[-180, 180]. An origin supplied in local mode is validated and retained but
local x/y are not recomputed from reference latitude/longitude.

The projection is a small-campus equirectangular approximation. It does not
measure walking distances or align a model automatically. Use local mode when
indoor estimates and measured outdoor points have already been converted to a
shared local frame; automatic mixed-mode fallback is intentionally unsupported.

## Connections

Required columns: `source,destination,distance_m,stairs`.

| Column | Rules |
| --- | --- |
| `source`, `destination` | Distinct existing node IDs in this bundle |
| `distance_m` | Positive finite metres, at least endpoint Euclidean distance including elevation |
| `stairs` | Case-insensitive `true/false`, `1/0`, or `yes/no`; blank is invalid |
| `edge_id` | Recommended stable unique ID for closures; generated if absent/blank |
| `name` | Optional walkway label; defaults to endpoint names |
| `accessibility` | `unknown` (default), `verified_step_free`, or `not_step_free` |
| `connection_type` | Optional walkway/stairs/ramp/elevator; must agree with the stairs boolean |
| `source_ids`, `notes` | Provenance override and descriptive notes |

Store each undirected pair once, regardless of edge ID. Reversed duplicates,
parallel connections, self-loops and unknown endpoints fail. `stairs=true` cannot
be `verified_step_free`. Stair avoidance does not certify wheelchair access.

Without an explicit edge ID, generation sorts the endpoint IDs and length-prefixes
them: `edge:<length>:<id>:<length>:<id>`. This avoids separator collisions and stays
stable if rows are reordered or endpoints reversed. For IDs `A` and `B`, the ID
is `edge:1:A:1:B`. Keep explicit edge IDs stable once closure controls or reports
refer to them. The loader does not silently repair distance/coordinate conflicts.

## Test queries

Required columns: `start,goal`. `destination` is accepted instead of `goal`, but
both headers together are rejected. Optional: `query_id,notes`.

Each endpoint must exist in this campus. Start equals goal and unreachable pairs
are valid test cases. Queries without IDs use an ordered length-prefixed ID:
`query:1:A:1:B` for A-to-B. Duplicate query IDs fail. For deliberately repeated
pairs, provide distinct explicit query IDs and document the different scenario;
this loader does not implement per-query closure or accessibility columns yet.

Member 3 can load query pairs independently:

```python
from core.csv_loader import load_test_queries_csv
from core.data_loader import load_campus

campus = load_campus('data/examples/synthetic_csv')
queries = load_test_queries_csv('data/examples/synthetic_csv/test_queries.csv', campus.nodes)
assert queries == campus.data['queries']
```

## Parsing, validation and errors

Files must be comma-separated UTF-8; an Excel UTF-8 BOM is accepted. Header and
cell boundary whitespace is stripped. Quoted commas/newlines are supported.
Physical blank lines are skipped; a structured empty record is invalid. Empty,
duplicate, missing or unknown headers, wrong cell counts, malformed quoting,
invalid numeric/boolean data and missing files fail with DatasetError.

Row errors identify filename, physical record-ending line, field and reason,
for example `connections.csv:2: distance_m: below 3D straight-line distance`.
Metadata errors identify metadata.json. The agent is not constructed until the
whole bundle passes normalization and the common Campus validator.

Header-only files can represent an empty collection template. Structural validity
is separate from assignment readiness: counts, connectivity and collected status
are checked through `readiness_issues()` or CLI `--require-ready`. The real-data
review, source quality, measurement uncertainty and representative query coverage
still require human verification. `building_dimensions.csv` and per-query
experiment settings are outside this chunk.

## Alignment audit

Metadata may carry model_alignment and control-point anchors; optional connection_type
preserves explicit floor transitions. See [coordinate alignment](coordinate-alignment.md)
for the metadata and real-data preparation checks. `--audit` accepts this CSV
bundle directly. These checks report discrepancies without editing input files.
