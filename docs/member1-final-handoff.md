# Member 1 final backend handoff

The Member 1 backend implementation and synthetic acceptance work are complete.
The report contribution, viva notes and reproducible verification command are
prepared. This is a backend handoff, not a declaration that the whole campus
project or measured-data acceptance is complete.

## Delivered

| Responsibility | Delivered evidence |
| --- | --- |
| Weighted graph / loading | core/graph.py, core/data_loader.py, core/csv_loader.py; JSON and CSV validation |
| Five algorithms | Separate BFS, DFS, UCS, A* and weighted bidirectional Dijkstra modules |
| Admissible heuristic | Metric 3D Euclidean estimate and edge-distance lower-bound validation |
| Goal-based agent | NavigationAgent.plan with shared SearchResult and explicit request errors |
| Closures / replanning | Request-local bidirectional closures, restoration and isolated-agent tests |
| Accessibility | Stair avoidance and optional declared-step-free policy with strict flag validation |
| Coordinates / alignment | Geographic conversion, explicit model transform/inverse and audit reports |
| Evaluation/frontend boundary | One-plan integration envelope, detached geometry and evaluation context |
| Verification | Backend/CLI tests, synthetic acceptance script and separate local UI checks |
| Report contribution | LaTeX source, shared-section drafts and checked BibTeX references in report/ |
| Viva preparation | member1-viva.md with implementation-specific explanations |

## Final verification record

Verified during finalization on 16 December 2026:

- Python 3.9.6 with Pytest 8.4.2: **89 backend tests passed**.
- Existing optional UI/renderer suite on Python 3.9.6: **11 tests passed**.
- Bundled Python 3.12.16 using unittest: **89 backend tests passed**; the 11
  optional UI tests were skipped because its UI dependencies were unavailable.
- `scripts/verify_backend.py`: **10 synthetic CLI acceptance checks passed**,
  including the expected rejection of synthetic submission readiness.
- Installed development environment: pip check found no broken requirements.

These are software verification counts, not real-campus performance experiments.
The optional UI suite is local and remains outside Member 1's backend commit set.

## Reproduce the backend checks

From the repository root, using the existing environment:

```sh
.venv/bin/python scripts/verify_backend.py
```

This runs backend tests while excluding the local UI test file, then checks five
algorithms, CSV routing, detours, unreachable/invalid closures, zero-length routes,
alignment auditing, synthetic readiness and strict declared-access filtering.
No files, data, commits or remote branches are changed. If the test suite has
already been run independently, `--skip-tests` performs CLI acceptance only and
states explicitly that tests were skipped.

For a new environment, follow README setup with `.[test]`. The backend imports
only the standard library; Pytest is for verification. No model/plotting packages
are needed for the published backend checks.

## Team handoff and pending acceptance

Member 2 must provide measured locations, connections, coordinates/elevations,
stairs/access evidence and sources. Run loading and `--audit --require-ready`
on that actual dataset, investigate errors, and review warnings before claiming
real-data readiness. Existing E-9/H-11 files are empty templates. Synthetic data
must not be relabeled collected or used to claim the 25-location/40-edge minimum.

Member 3 must supply at least ten representative measured-data queries, repeated
runtime measurements, separate peak Python-allocation measurements, the required
comparison tables/plots and the mandatory 2D visualization. The integration
adapter's memory field is intentionally None; it is not a measured zero.

Member 4 must align independent model landmarks, confirm mesh axes/units, adopt
the integration contract if useful, render real floor/path geometry and complete
the frontend. The preserved local UI prototype still uses invented geometry.
Actual integration against teammates' branches remains a joint acceptance task.

The group must assemble/review the full 8–15-page IEEE LaTeX report, citations,
AI disclosure and accurate contribution statement, then perform the final demo
and viva rehearsal. Member 1's report sources are in report/README.md. Update the
pending-work passages only after real measurements/experiments/integration exist.

## Repository publication

All commits, pushes and the final main merge are performed by the user. Publish
Member 1's report sources as chunk 8, then the final verification/handoff as
chunk 9. Explicit path lists are in backend-chunks.md. Do not stage the local
app.py, .streamlit/, visualization/, or tests/test_ui.py as part of these commits.
Generated report PDFs/build files are ignored. A compiled IEEE preview is
supplied separately for review; it is not the complete team submission.
