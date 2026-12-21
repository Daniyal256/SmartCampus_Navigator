# Member 3 — Evaluation, testing and 2D visualization

Branch: `feature/evaluation`. This document is the handoff for Member 3's
share of the plan (15%): test query validation, execution-time and memory
measurement, path cost and expanded nodes, benchmarking all five algorithms,
comparison tables and charts, the mandatory NetworkX/Matplotlib 2D graph,
and system testing plus the report sections.

> **Status of the numbers.** `results/` now holds the benchmark on Member 2's
> **E-9 draft network** (`data/campuses/e9`, 49 locations, 63 connections,
> status `template`). A campus user confirmed E63 exists. Lengths and
> alignments await field checks. Stairs and
> accessibility are placeholders. Report these as simulation results. After the
> field survey, rerun the two commands under "Rerun after the survey".
> The earlier rehearsal on the invented 37-location campus is kept in
> `results/synthetic_benchmark/` and is not used in the report.

## Files owned

```text
evaluation/
  metrics.py              Scenario loading + measurement of the four metrics
  benchmark.py            Runs 5 algorithms x all scenarios, writes results/
  comparison.py           Independent NetworkX verification, summaries, tables, LaTeX
  charts.py               Four metric charts + overview (Matplotlib PNG)
  synthetic_campus.py     Generator for the synthetic benchmark bundle
  scenarios/e9.csv        18 E-9 scenarios (Member 2's Q01-Q10 + closures, step-free, edge case)
  scenarios/synthetic_benchmark.csv   17 scenarios for the invented rehearsal campus
visualization/graph_2d.py Mandatory 2D NetworkX/Matplotlib route graph
data/examples/synthetic_benchmark/  Generated CSV bundle (invented layout)
results/                  benchmark_results.csv, algorithm_comparison.csv/.md/.tex,
                          tables/, charts/, graphs/, run_info.json, report_macros.tex
tests/test_evaluation.py  Evaluation, verification, system and E-9 tests (37 tests)
report/member3-*.tex/.bib Experiments, results and performance-analysis sections
```

Member 1 had already written `tests/test_integration.py` (backend consumer
contract), so Member 3's integration/system tests are in `tests/test_evaluation.py`
rather than overwriting it.

## Install and run

```sh
python -m pip install -e '.[test,eval]'
python -m pytest -q                       # whole suite (backend + evaluation)
python -m evaluation.benchmark --repeats 100 --warmup 5      # E-9 (default) -> results/
python -m visualization.graph_2d --start N16 --goal N12 --algorithm all \
    --out results/graphs/Q08_all_algorithms.png
python -m evaluation.benchmark --dataset data/examples/synthetic_benchmark \
    --out results/synthetic_benchmark                           # rehearsal campus
```

Useful options:

```sh
python -m evaluation.benchmark --algorithms ucs astar        # subset
python -m evaluation.charts --results results/benchmark_results.csv   # redraw charts only
python -m visualization.graph_2d --start N01 --goal N25 --algorithm astar \
    --block E15 --block E31 --out results/graphs/B04_blocked_replan.png
```

The benchmark exits with status 1 if any route fails verification.

## Rerun after the survey

When Member 2 updates `data/campuses/e9` (verified lengths, real stairs and
accessibility, status `collected`):

1. Check that `evaluation/scenarios/e9.csv` still uses valid node and edge IDs.
   Then add a `avoid_stairs=true` scenario on a route that has real stairs. On
   the draft, that filter has no effect because every edge is recorded as stair-free.
2. Run `python -m evaluation.benchmark --repeats 100 --warmup 5`, then redraw
   the two graphs listed above.
3. Recompile the report. Check the sentences marked `% DATASET-SPECIFIC`
   (named routes and distances). The tests in `tests/test_evaluation.py`
   that pin E-9 values (77.244 m, 146.23 m) will flag any route changes.

### Scenario CSV format

```text
query_id,start,goal,blocked_edges,avoid_stairs,require_step_free,category,notes
S12,parking_a,b_lab_2,lawn_ne__b_entrance,false,false,blocked,Block B ramp closed
S17,library,cafeteria,lawn_centre__library;main_walk_2__cafeteria,false,false,blocked,Two closures
```

`blocked_edges` is semicolon-separated edge IDs; booleans accept true/false,
1/0, yes/no. Unknown locations, unknown edges, duplicate IDs and bad booleans are
rejected with the file name and line number.

## Metric definitions (state these with every table)

| Metric | Definition |
| --- | --- |
| Path cost | Sum of route edge weights in metres. Cost ratio = cost / NetworkX minimum (1.0 = shortest). |
| Expanded nodes | `SearchResult.nodes_expanded`: neighbour-processing events. Bidirectional counts both sides; unique locations are also recorded. |
| Execution time | `perf_counter()` around the algorithm function only, graph prepared once; warm-up, then N repeats; median reported (mean, std, min also saved). End-to-end `agent.plan()` time saved separately as `plan_median_ms`. |
| Memory | `tracemalloc` peak Python allocations above the pre-call level, separate untimed calls (median of 3). Not process RSS. |

## Verification

`evaluation/comparison.py` rebuilds the graph from raw edge records, applies the
scenario's closures/stairs/step-free filters itself, and uses NetworkX Dijkstra
and unweighted shortest path as an oracle. Each run is checked for: correct
endpoints, permitted and existing edges, no repeated locations, reported cost
= edge sum, reachability agreement, UCS/A*/bidirectional = minimum cost, and
BFS = minimum hops. DFS is checked for validity only. The `verification` column
reads `optimal`, `min_hops`, `valid`, `unreachable` or `FAIL: …`.

## Current E-9 draft results (100 repeats, 18 scenarios, 90 runs, 0 failures)

See `results/algorithm_comparison.md`. UCS, A* and bidirectional search were
always shortest. BFS matched the shortest route in 11 of 15 reachable runs (worst
case 1.47x, B01). DFS matched it in 4 (worst case 26.9x, Q02). A* expanded about
half as many nodes as UCS (10.2 vs 20.6). Bidirectional search used the most time
and memory. B02, B06 and A01 have no route, as expected.

The E63 run retained all 18 scenarios and five warm-ups. The only changed
route costs were in B04 (E15 and E31 closed). UCS, A* and bidirectional
search used E63 and improved from 462.581 to 460.729 m. Their mean nonzero
route cost moved from 190.39 to 190.26 m. This run used CPython 3.12.10
on Windows. The earlier Linux run used CPython 3.13.18, so timing and
allocation differences cannot be attributed solely to E63.

## 2D graph conventions

Node positions are local x/y metres (E-9: origin N01 Main Entrance, x east,
y north). Upper floors, if a dataset has them, are drawn offset by (22 m, 30 m)
per floor for display only. Edges are drawn straight between nodes; Member 4's
3D view can use `path_points.csv` for the traced bends. Grey solid line = walkway, dashed =
stairs, red dotted with x = closed, thick coloured line = route. Each algorithm
keeps the same colour in the 2D graph and in all charts. For Streamlit (Member 4):
`st.pyplot(draw_route(campus, result, blocked_edges=closures))`.

## Viva notes

- Why median time? Microsecond timings have outliers from OS scheduling; the
  median is robust. Warm-up removes first-call effects.
- Why separate memory runs? tracemalloc slows Python down several times, so
  timing under tracing would be wrong.
- Why NetworkX in evaluation if algorithms must be from scratch? It is only a
  reference oracle and drawing library; the searched routes come from our code.
- Why is bidirectional slower here? Two heaps, two parent maps, and a stopping
  rule that must prove optimality. Its depth advantage pays off on much larger graphs.
- Why does BFS sometimes expand fewer nodes than A*? BFS stops at the first
  discovery by hop count; it does less work because it ignores distance.
