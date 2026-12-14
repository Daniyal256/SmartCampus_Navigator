# Member 1 delivery chunks

Work on `Daniyal`; `main` is the final integration branch. The user handles all
commits, pushes and merges. Stage explicit paths instead of `git add .` so local
frontend files are not accidentally included in backend work.

## Current progress

| Chunk | Scope | Status |
| --- | --- | --- |
| 1 | Weighted graph, JSON validation, coordinates, filters, shared result type and data tests | Committed and pushed: `3e0717f` |
| 2 | Five algorithms, weighted bidirectional Dijkstra, navigation agent, CLI, backend tests and API documentation | Committed and pushed: `692818a` |
| 3 | Backend-only README, team handoff, delivery plan and API documentation review | Committed and pushed |
| 4 | CSV ingestion, source/origin metadata and CSV validation tests | Committed and pushed; confirm contract with Member 2 |
| 5 | Alignment transforms, coordinate/model/floor audits and synthetic rehearsal | Prepared locally; real-data sign-off pending Member 2/4 inputs |
| 6 | Accessibility/replanning review using the real graph | Existing filters implemented; real-data verification pending |
| 7 | Backend integration verification with Members 3 and 4 | Synthetic contract tested; team integration pending |
| 8 | Member 1 report sections and shared contributions | Not drafted here |
| 9 | Final backend validation, viva preparation and reviewed merge | Final stage |

The local history was restarted earlier with a shared initialization commit for
`main` and `Daniyal`. The user has already published chunks 1–4 on the new
history. Subsequent chunk pushes are normal pushes; do not repeat the historical
force-with-lease replacement procedure. Earlier Git metadata and working files
were backed up outside the repository before that reset.

## Chunk 5: exact review and commit scope

This chunk prepares real-data checks using invented data; it does not claim that
real coordinates, a survey or a Blender model have been aligned or verified.

- `core/alignment.py`, `core/validation.py`: explicit transform and audit report.
- `core/data_loader.py`, `core/csv_loader.py`: optional origin, alignment metadata
  and floor-connection type validation, preserving existing data contracts.
- `cli.py`: JSON audit output and explicit tolerances.
- `data/examples/synthetic_alignment.json`, `tests/test_alignment.py`: synthetic
  control points, stairs/ramp floor connections and regression tests.
- README and alignment/data/API/handoff/chunk documentation updates.

```sh
.venv/bin/python -m pytest tests/test_algorithms.py tests/test_core.py tests/test_data.py tests/test_csv_loader.py tests/test_alignment.py tests/test_cli.py -q

git add core/alignment.py core/validation.py core/data_loader.py core/csv_loader.py cli.py
git add data/examples/synthetic_alignment.json tests/test_alignment.py
git add README.md docs/coordinate-alignment.md docs/csv-datasets.md docs/dataset-format.md
git add docs/backend-handoff.md docs/backend-chunks.md docs/search.md
git diff --cached --stat
git diff --cached
```

Suggested message: `Add coordinate alignment and real-data preparation audits`.
The user reviews, commits and pushes when ready. No preparation step stages,
commits or pushes automatically. The current UI is preserved outside this set.

## Boundaries for later chunks

4. Implemented: CSV parsing, normalization, stable IDs, provenance, origin metadata
   and malformed-input tests. Confirm the schema with Member 2 before real collection.
5. Implemented: explicit model transform and alignment/floor/topology audits with
   synthetic rehearsal. Obtain measured coordinates and independent mesh control
   points, run the checks and review warnings before claiming real-data alignment.
6. Review actual stairs/access data, temporary closures, restoration after a
   closure, disconnected destinations and invalid requests. Do not certify
   wheelchair routing using stair avoidance alone.
7. Check evaluation/frontend adapters against SearchResult and metric boundaries.
   Member 3 owns repeated benchmarks and the mandatory 2D visualization; Member 4
   owns Blender/GLB/Trimesh and frontend integration.
8. Write related work, AI methodology and backend implementation. Contribute to
   shared abstract/conclusion and ethics sections; cite sources, disclose AI
   assistance and record actual contributions.
9. Run the final backend checks on the real dataset, review documentation and
   prepare for the viva. Merge reviewed work into `main` only when the team is
   ready; do not include unrelated frontend changes in a backend commit.

## Preserve the local integration prototype

Keep `app.py`, `.streamlit/`, `visualization/`, and `tests/test_ui.py` outside
Member 1's backend commits. They may remain untracked locally and are not
required to reproduce backend setup or examples from the published branch.
Preserving them does not attribute another member's contributions or mark the
final application complete.
