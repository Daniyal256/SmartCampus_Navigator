# Submission evidence for G-01

Audit against the supplied requirements. No separate assignment brief was found in the tracked files. Results apply to the E-9 simulation and the code through babaaf5. Paths are relative to the repository root.

| Requirement | Evidence | Outcome |
|---|---|---|
| Python and five original searches | algorithms/{bfs,dfs,ucs,astar,bidirectional}.py, _common.py, search.py | Implemented in Python. NetworkX supplies independent checks and drawings |
| Weighted graph and admissible A* | core/graph.py, core/heuristics.py, core/coordinates.py | Positive two-way weights bound straight-line displacement |
| CSV, at least 25 locations and 40 edges | data/campuses/e9/{locations,connections,path_points}.csv | 25 destinations + 24 junctions, 63 edges, 228 samples |
| Endpoints, algorithm, route, cost and interface | app.py, frontend/planner.py, tests/test_streamlit_app.py | Interactive Streamlit planner with ordered steps |
| NetworkX and Matplotlib | visualization/graph_2d.py, results/graphs/Q08_all_algorithms.png | 2D alternative uses the same search result |
| Five methods, at least ten queries, four metrics | evaluation/metrics.py, evaluation/comparison.py, results/benchmark_results.csv | 18 scenarios, 90 rows, costs, expansions, repeated timings and traced allocation peaks |
| Saved results consistent | results/run_info.json, results/tables/, results/charts/, results/report_macros.tex | Replayed 90 reachability and cost outcomes. Derived CSV, Markdown, TeX and five chart PNGs matched saved files byte for byte |
| Blocking, reopening and access policies | core/agent.py, core/accessibility.py, tests/test_viewer_3d.py | Fresh request filters. Strict step-free unavailable for distinct E-9 nodes |
| Interactive textured model | blender/e9_campus.glb, frontend/viewer/public/, frontend/viewer_3d.py, tests/test_campus_exports.py | 25 destination representations, nine source footprints, 13 outline conflicts retained |
| Browser and automated verification | frontend/viewer/browser-check.cjs, docs/screenshots/phase5/, tests/ | Phase 5 Chrome and user review passed. Final pytest passed 164 tests and 6,188 subtests |
| Four contributors | 9295537 Daniyal, 568e522 shxabdullah, 3e062be ZainAli369, babaaf5 Abdul Moeed | [Roles and handoffs](../README.md#team-and-submission) match branch history. Planned shares do not measure effort |
| IEEE paper | [Compiled report](../report/Smart_Campus_Navigator_Report.pdf), report/main.tex and report/package_overleaf.py | Approved Overleaf PDF, 10 pages. Title page and student details verified |

## Final A* checks

| Request | Observed |
|---|---|
| N01 to N03 | 77.244 m |
| N19 to N21 | E63, 57.544 m |
| Close E63 | E48, E49, E55, E52, 108.679 m |
| Reopen | 57.544 m |
| N21 to N19 | 57.544 m |
| N21 to itself | 0 m, no line |
| Close E63 and E48 from N19 to N21 | Unreachable, no line or cost |
| Strict step-free N19 to N21 | No verified route, no line or cost |

The browser observations come from Phase 5. The final pass checked backend outcomes and automated overlay contracts without repeating the browser run. Source imagery is excluded from the submission where redistribution rights are uncertain.
