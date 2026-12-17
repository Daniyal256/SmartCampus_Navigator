# Member 2 | Air University E-9 integration handoff

**Use this package for simulation and team testing.** The field survey and independent 3D alignment are pending. All 62 walking links are candidates.

## Run in the team repository

Run these commands from the repository root on the campus data branch. The dataset was tested with the Member 1 backend at commit 9295537. Use the explicit CSV directory because the default catalog still selects the empty E-9 template.

```powershell
python -m scripts.validate_dataset
python -m cli --dataset data/campuses/e9 --start N01 --goal N03 --algorithm all
python -m cli --dataset data/campuses/e9 --start N01 --goal N05 --block E05
```

The first routing example goes from Main Entrance to Central Library. The minimum draft cost is 77.244 m. Closing E05 on the auditorium example gives a 146.230 m detour. The separate submission check with `--audit --require-ready` exits 1 because status is `template`.

## Verification results

- The 49 nodes and 62 edge records match the source workbook. The simulation recomputes lengths from 160 trace segments, since 15 original lengths are below the distances between the routing pins. Original lengths remain in field_checks.csv.
- All 89 unit tests and 10 backend CLI checks passed. An independent Floyd-Warshall calculation checked weighted costs and minimum hop counts across all 2,401 ordered endpoint pairs, including same-point requests. All five algorithms returned valid results. Closing each edge individually across the ten test queries added 3,100 checks.
- The nine model footprints, approximate dimensions and heights match the source calculations. Twelve other site records have no separate model. See data/campuses/e9/data_sources.md for assumptions, credits and survey notes.

## What to review

- **Member 3** can use test_queries.csv for simulated comparisons. The A* route for Q08 (A Block to Mini Block) uses E46 and E61, both flagged for building overlap. Blocking all 13 flagged paths makes Q08 unreachable. Query notes describe extra scenarios to run separately.
- **Member 4** can load the buildings from metadata.json and draw the bends from path_points.csv. N01 is the local origin. Eighteen destination pins were moved to candidate approaches. The maps, heights and routes require review against actual entrances.
- **Accessibility** is unknown on every segment. The stairs column in connections.csv uses false as a simulation placeholder. Strict step-free routing excludes all links. The results cannot establish wheelchair access. The reference workbook uses different labels from the loader. Keep unknown where evidence is missing. Use verified_step_free only with confirmed step-free access and not_step_free for confirmed barriers. Changes in Excel do not automatically update the routing CSV files.
- **Report** material lives in report/member2-sections.tex. Use it within the team's IEEEtran document with amsmath. Reconcile the ethics and contribution paragraphs with the other authors.
