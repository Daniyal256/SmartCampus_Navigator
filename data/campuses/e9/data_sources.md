# Air University E-9 walking network

This simulation uses the E-9 campus ID inferred from the supplied locations. The catalog still selects the empty template. From the repository root, run the draft directly.

```powershell
python -m scripts.validate_dataset
python -m cli --dataset data/campuses/e9 --start N01 --goal N03 --algorithm all
python -m cli --dataset data/campuses/e9 --audit --require-ready
```

The final command should fail while the dataset is a draft. The validator checks reachability and compares weighted costs, with UCS as the reference. Member 3 should also use an independent reference for evaluation.

## Source records

The references folder contains the original sketch, the numbered sketch, the draft connection map and AU Walking Network.xlsx. The workbook records a [Google Maps satellite review](https://www.google.com/maps/@33.713734,73.026449,17z/data=!3m1!1e3) on 17 December 2026. This is the source review date. The original pin collection dates are unknown.

- The nodes sheet preserves the 25 supplied pins. The routing version uses 18 proposed access points, seven retained pins and 24 proposed junctions. Check entrances before using these coordinates for navigation.
- The connections sheet labels E01–E05 as Google Maps measurements and 57 other lengths as satellite estimates. The original readings and route-specific survey notes appear in field_checks.csv. All 62 are pending.
- Fifteen original lengths fall below the direct distance between routing pins. The original E01–E62 weights use the sum of projected trace segments rounded upward to the next millimetre. The extra digits prevent rounding errors in validation. They do not represent survey accuracy. The first five traces approximate the measured paths.

## E63 correction

On 21 December 2026 a campus user confirmed the existence of the Futsal Ground–C Block connection. The workbook and reference map predate E63. The current CSV bundle contains 49 nodes (25 destinations and 24 junctions), 63 two-way connections and 228 ordered points across 165 segments. The original 62 records use the default workbook source. E63 uses the separate `e63_confirmation` source.

The approved simulation alignment bends around the north and west sides of the pitch from N19 to N21. Its six local points give 57.54406 m, rounded to the nearest millimetre for the approved 57.544 m cost. This exceeds the 48.42989 m endpoint separation, retaining the A* lower bound. The 13 outline flags are unchanged. All 63 field checks remain pending. Check length, actual bends, public access in both directions, stairs and accessibility on site. The user confirmed existence only.

## Team handoff

Member 4 can use N01 at (0, 0), x east and y north in metres. The map image uses a different display offset. Elevation defaults to zero for this planar draft. Draw path_points.csv in sequence order per edge and reverse it for reverse traversal. The standard backend returns node coordinates only. Check model alignment at multiple landmarks. The buildings array in metadata.json contains nine blocks ready for a draft exterior model. Use footprint_m and height_m. Twelve additional site records lack confirmed outlines and may share structures.

Member 3 can run all ten query pairs without closures, then repeat Q09 with E05 closed and Q10 with E54 closed. The former takes a detour and the latter isolates parking. Query notes do not apply filters automatically.

## Satellite height estimates

Source: [Google Research, Open Buildings 2.5D Temporal V1](https://sites.research.google/gr/open-buildings/temporal), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Contains modified Copernicus Sentinel-2 data (2023). The [2023 index](https://storage.googleapis.com/open-buildings-temporal-data/v1/manifests/39_EPSG_32643_2023_06_30.json) identifies [the campus raster](https://storage.googleapis.com/open-buildings-temporal-data/v1/geotiffs/38dfc_2023_06_30/tile_rRKByovdTH8.tif) in EPSG:32643.

For each outline, sample the building_height band at integer metre points inside the local polygon. Convert points back to geographic coordinates and then UTM zone 43N. Use the containing pixel at each point. The median of positive values up to 100 m gives the model height above local terrain. The register records the retained count in height_samples and the total sampled in grid_points. The effective resolution is about 4 m, so adjacent samples are correlated. Roof shifts, changes since 2023 and varying roof levels can affect the estimates. Floor counts remain unknown. These heights only affect rendering.

## Survey limitations

Prioritize E06, E12, E17, E18, E36, E38, E39, E40, E43, E44, E46, E61 and E62. Sampling every trace at intervals of at most 0.25 m identified points inside mapped footprints on these edges. The outline_review column identifies the buildings. Check for a real entrance, covered passage, pin error or tracing error. Removing all 13 would disconnect IAA, Mini Block, Hall1, Common Room and Sports Complex 2 from the main entrance. Record how each conflict was resolved in evidence before clearing its flag. Use checked_on in YYYY-MM-DD format and two_way=yes for a confirmed two-way path.

The nine polygons in building_dimensions.csv come from [© OpenStreetMap contributors, ODbL 1.0](https://www.openstreetmap.org/copyright). Each source link identifies the original way. The length and width are the long and short sides of a minimum-area enclosing rectangle calculated in local metres by testing each convex hull edge orientation. These approximate outer spans include recesses. The ordered corners are relative to N01. No tagged heights or floor counts were available for these nine outlines. Check shared structures before treating each destination as a separate building. E-9 site names and entrance associations are provisional.

[Air University, Campus Access](https://au.edu.pk/Pages/QEC_WEB/pdf/Social%20Impact_2024/campus_accessible_for_disable_students_Final.pdf) describes ramps and accessible entrances generally. Individual segment status requires observation. Check E04 especially near the library. Record a parallel ramp as its own path with real intermediate points where necessary.

Start with E01–E05. Check both directions and each door, record field_m, stairs, accessibility, date and evidence in field_checks.csv, and set status to Verified only after checking. Use true or false for stairs. Use unknown, verified_step_free or not_step_free for accessibility. Exclude unusable paths from the routing files. Recheck all adjoining traces if a pin moves.

Replace draft lengths in connections.csv with measured lengths and add survey sources to metadata.json. Recheck connectivity, measurements and queries before setting collected status. Update the report counts after revisions.

## Edit stair markings

Two user-reported stairways are marked in [connections.csv](connections.csv). E14 approaches the IAA–Auditorium junction (N28) from the lawn path junction (N29). The stairs are reported where that link meets N28. E29 connects TUCK Shop (N24) and Cafe (N18). Both still have pending field checks. The remaining unverified connections use `stairs=false` as a simulation assumption.

Find a link by `edge_id` in `connections.csv`. To mark stairs, set `stairs` to `true` and `accessibility` to `not_step_free`. To remove the stair marking, set `stairs` to `false` and use `unknown` unless you have evidence for a different accessibility status. Record the reason in the corresponding [field check](field_checks.csv). Save the CSV and rerun the route with **Avoid stairs**. Run `python -m scripts.validate_dataset` from the repository root to check the edited bundle.

To position a stair label at a link's endpoint, set the edge ID and endpoint node ID under `stair_marker_nodes` in [metadata.json](metadata.json). Otherwise the viewer places the label near the middle of the link.
