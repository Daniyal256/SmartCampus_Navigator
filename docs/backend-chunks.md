# Member 1 delivery chunks

Work on `Daniyal`; `main` is the final integration branch. The user handles all
commits, pushes and merges. Stage explicit paths instead of `git add .` so local
frontend files are not accidentally included in backend work.

## Current progress

| Chunk | Scope | Status |
| --- | --- | --- |
| 1 | Weighted graph, JSON validation, coordinates, filters, shared result type and data tests | Committed and pushed: `3e0717f` |
| 2 | Five algorithms, weighted bidirectional Dijkstra, navigation agent, CLI, backend tests and API documentation | Committed and pushed: `692818a` |
| 3 | Backend-only README, team handoff, delivery plan and API documentation review | Prepared locally for review |
| 4 | CSV ingestion and agreed source/origin metadata | Not implemented |
| 5 | Measured-data alignment, elevations and heuristic/connection checks | Pending Member 2 data |
| 6 | Accessibility/replanning review using the real graph | Existing filters implemented; real-data verification pending |
| 7 | Backend integration verification with Members 3 and 4 | Synthetic contract tested; team integration pending |
| 8 | Member 1 report sections and shared contributions | Not drafted here |
| 9 | Final backend validation, viva preparation and reviewed merge | Final stage |

The local history was restarted earlier with a shared initialization commit for
`main` and `Daniyal`. The user has already published chunks 1 and 2 on the new
history. Subsequent chunk pushes are normal pushes; do not repeat the historical
force-with-lease replacement procedure. Earlier Git metadata and working files
were backed up outside the repository before that reset.

## Chunk 3: exact review and commit scope

Files:

- `README.md`: backend setup, module ownership, guarantees, CLI/API and limitations.
- `docs/backend-handoff.md`: concrete data, evaluation and frontend contracts.
- `docs/backend-chunks.md`: current progress and remaining Member 1 work.
- `docs/search.md`: reviewed API/metric definitions with corrected command formatting.

Validate from the project root, then stage only those files:

```sh
.venv/bin/python -m pytest tests/test_algorithms.py tests/test_core.py tests/test_data.py tests/test_cli.py -q

git add README.md docs/backend-handoff.md docs/backend-chunks.md docs/search.md
git diff --cached --stat
git diff --cached
```

After review, the user may run:

```sh
git commit -m "Document Member 1 backend setup and team handoff"
git push origin Daniyal
```

No documentation preparation step stages files, creates commits or pushes
automatically. Backend implementation and frontend behavior are unchanged in
this documentation chunk. Code examples describe the current implementation;
CSV support, real mapping and benchmark results are explicitly pending.

## Boundaries for later chunks

4. Agree the CSV schema with Member 2, then implement parsing, normalization,
   stable connection IDs, sources, origin metadata and malformed-input tests.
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
Member 1's documentation commit. They may remain untracked locally and are not
required to reproduce backend setup or examples from the published branch.
Preserving them does not attribute another member's contributions or mark the
final application complete.
