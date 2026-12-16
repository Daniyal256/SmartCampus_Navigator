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
| 5 | Alignment transforms, coordinate/model/floor audits and synthetic rehearsal | Committed and pushed: `8b9a838`; real-data sign-off pending |
| 6 | Accessibility, closures and repeated replanning | Committed and pushed: `a77b678`; real-data verification pending |
| 7 | Backend consumer adapter and integration verification | Prepared locally; synthetic contracts checked; actual team-module acceptance pending |
| 8 | Member 1 report sections and shared contributions | Not drafted here |
| 9 | Final backend validation, viva preparation and reviewed merge | Final stage |

The local history was restarted earlier with a shared initialization commit for
`main` and `Daniyal`. The user has already published chunks 1–6 on the new
history. Subsequent chunk pushes are normal pushes; do not repeat the historical
force-with-lease replacement procedure. Earlier Git metadata and working files
were backed up outside the repository before that reset.

## Chunk 7: exact review and commit scope

This chunk prepares Member 1's evaluation/rendering handoff. It does not claim
completed benchmarks, GLB conversion, real-data accuracy or final UI integration.

- `core/integration.py`: one-plan envelope with request context, copied route
  geometry/model transform, original result and flat evaluation record.
- `core/accessibility.py`: shared closure normalization so generator inputs can
  be consumed once without losing policy context. Existing behavior is retained.
- `tests/test_integration.py`: backend consumer-contract checks without UI imports.
- `docs/backend-integration.md`, README/API/handoff/chunk documentation updates.

```sh
.venv/bin/python -m pytest tests/test_algorithms.py tests/test_core.py tests/test_data.py tests/test_csv_loader.py tests/test_alignment.py tests/test_accessibility.py tests/test_integration.py tests/test_cli.py -q

git add core/integration.py core/accessibility.py tests/test_integration.py
git add docs/backend-integration.md README.md docs/backend-handoff.md docs/search.md docs/backend-chunks.md
git diff --cached --stat
git diff --cached
```

Suggested message: `Add backend integration envelope and consumer contract tests`.
The user reviews, commits and pushes when ready. No preparation step stages,
commits or pushes automatically. Local frontend files remain outside this set.

## Boundaries for later chunks

4. Implemented: CSV parsing, normalization, stable IDs, provenance, origin metadata
   and malformed-input tests. Confirm the schema with Member 2 before real collection.
5. Implemented: explicit model transform and alignment/floor/topology audits with
   synthetic rehearsal. Obtain measured coordinates and independent mesh control
   points, run the checks and review warnings before claiming real-data alignment.
6. Implemented/reviewed on synthetic data: strict filter input checks, declared
   step-free policy, closures/restoration, isolated agents and no-route handling.
   Member 2 must still verify actual stairs/access evidence; no physical access
   certification is claimed.
7. Implemented on synthetic fixtures: detached geometry/context/evaluation adapter
   and backend consumer-contract tests. Actual acceptance with Members 3/4 and real
   data remains pending. Member 3 owns repeated benchmarks, memory and the mandatory
   2D graph; Member 4 owns Blender/GLB/Trimesh and frontend integration.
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
