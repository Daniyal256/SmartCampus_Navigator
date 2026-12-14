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
| 4 | CSV ingestion, source/origin metadata and CSV validation tests | Implemented locally for review; confirm contract with Member 2 |
| 5 | Measured-data alignment, elevations and heuristic/connection checks | Pending Member 2 data |
| 6 | Accessibility/replanning review using the real graph | Existing filters implemented; real-data verification pending |
| 7 | Backend integration verification with Members 3 and 4 | Synthetic contract tested; team integration pending |
| 8 | Member 1 report sections and shared contributions | Not drafted here |
| 9 | Final backend validation, viva preparation and reviewed merge | Final stage |

The local history was restarted earlier with a shared initialization commit for
`main` and `Daniyal`. The user has already published chunks 1–3 on the new
history. Subsequent chunk pushes are normal pushes; do not repeat the historical
force-with-lease replacement procedure. Earlier Git metadata and working files
were backed up outside the repository before that reset.

## Chunk 4: exact review and commit scope

Backend changes:

- `core/csv_loader.py`: parsing, normalization, stable IDs, provenance and coordinate handling.
- `core/data_loader.py`: JSON/CSV directory dispatch with the same Campus output.
- `cli.py`: dataset help accepts a JSON file or CSV directory.
- `tests/test_csv_loader.py`: malformed-input and normalized-graph/route equivalence checks.
- `data/examples/synthetic_csv/`: invented CSV fixture and source metadata.
- `docs/csv-datasets.md` and the updated README/API/handoff/data-format/chunk docs.

Validate, then stage explicitly:

```sh
.venv/bin/python -m pytest tests/test_algorithms.py tests/test_core.py tests/test_data.py tests/test_csv_loader.py tests/test_cli.py -q

git add core/csv_loader.py core/data_loader.py cli.py tests/test_csv_loader.py
git add data/examples/synthetic_csv
git add README.md docs/csv-datasets.md docs/dataset-format.md
git add docs/backend-handoff.md docs/backend-chunks.md docs/search.md
git diff --cached --stat
git diff --cached
```

Suggested message: `Add validated campus CSV loading and query ingestion`.
The user reviews, commits and pushes when ready. Documentation preparation never
stages files or performs Git actions automatically. The existing frontend is
unchanged, JSON files remain supported, and no real campus measurements or
experimental benchmark results are claimed.

## Boundaries for later chunks

4. Implemented: CSV parsing, normalization, stable IDs, provenance, origin metadata
   and malformed-input tests. Confirm the schema with Member 2 before real collection.
5. Integrate measured coordinates and walking distances, validate 3D lower bounds,
   document estimates, and confirm campus separation and floor connections.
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
