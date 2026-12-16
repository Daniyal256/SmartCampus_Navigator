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
| 7 | Backend consumer adapter and integration verification | Committed and pushed: `6e2a617`; actual team-module acceptance pending |
| 8 | Member 1 report sections and shared contributions | LaTeX source and checked references prepared locally; team assembly pending |
| 9 | Final backend validation and viva/handoff package | Verified on synthetic data; user publication and final team merge pending |

The local history was restarted earlier with a shared initialization commit for
`main` and `Daniyal`. The user has already published chunks 1–7 on the new
history. Subsequent chunk pushes are normal pushes; do not repeat the historical
force-with-lease replacement procedure. Earlier Git metadata and working files
were backed up outside the repository before that reset.

## Chunk 8: report contribution

Files in `report/` contain Member 1's LaTeX sections, shared abstract/conclusion
drafts, a BibTeX database and a standalone IEEE preview wrapper. Review this
material before copying it into the team's full report. Synthetic verification
is not presented as measured-campus evaluation or another member's work.

```sh
git add report/README.md report/member1-sections.tex report/member1-shared-drafts.tex
git add report/member1-references.bib report/member1-preview.tex
git diff --cached --stat
git diff --cached
git commit -m "Add Member 1 IEEE report contribution"
```

## Chunk 9: final verification and handoff

```sh
.venv/bin/python scripts/verify_backend.py

git add .gitignore scripts/verify_backend.py
git add docs/member1-final-handoff.md docs/member1-viva.md
git add README.md docs/backend-handoff.md docs/backend-chunks.md
git diff --cached --stat
git diff --cached
git commit -m "Finalize Member 1 backend verification and handoff"
git push origin Daniyal
```

Only the user runs these Git commands. Both commits may be pushed together or
individually. Do not stage frontend files or generated report PDFs. The final
main merge should wait for actual team integration and measured-data acceptance.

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
8. Prepared: Member 1 LaTeX report sections, shared abstract/conclusion drafts,
   ethics/contribution disclosure and checked references. Integrate/reconcile with
   the team report and actual results before final submission.
9. Completed on synthetic data: final verification command, supported-Python
   checks, handoff record and viva preparation. Real-data rerun and final main
   merge remain conditional on the team being ready.

## Preserve the local integration prototype

Keep `app.py`, `.streamlit/`, `visualization/`, and `tests/test_ui.py` outside
Member 1's backend commits. They may remain untracked locally and are not
required to reproduce backend setup or examples from the published branch.
Preserving them does not attribute another member's contributions or mark the
final application complete.
