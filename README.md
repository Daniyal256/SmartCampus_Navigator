# Smart Campus Navigator

AI Lab Group 01 project: from-scratch graph search, walking-route planning, and
2D/3D visualization. E-9 and H-11 are supported as **independent campuses**.
No inter-campus walking route is defined.

## Current stage

Implemented: package structure, versioned JSON dataset format, campus catalog,
validation/search CLI, undirected graph construction, temporary walkway closures,
stairs filtering, and all five from-scratch search algorithms with a shared
result format. Benchmarks and UI are the next stages.

The two campus files are **empty collection templates**, not verified maps.
The small synthetic example is only for development. It does not satisfy the
assignment's dataset or evaluation minimums.

## Setup

Python 3.9 or newer. From the project root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
smart-navigator
smart-navigator --dataset data/examples/synthetic_demo.json
```

The foundation has no runtime dependencies. Install the future visualization
dependencies when working on that stage:

```sh
python -m pip install -e '.[ui]'
```

To validate and test without installing anything:

```sh
PYTHONPATH=src python3 -m smart_navigator
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

`--catalog PATH` selects another campus catalog. `--dataset PATH` validates one
file instead. Paths are relative to the working directory, except campus file
paths inside a catalog, which are relative to that catalog.

```sh
PYTHONPATH=src python3 -m smart_navigator --require-ready
```

Validation exit codes: `0` structurally valid (even if still a template); `1`
valid but below readiness targets when `--require-ready` is used; `2`
malformed/invalid input.
Readiness checks counts, connectivity and collected status; human review must
still verify measurement quality, sources and benchmark coverage.

## Run the search algorithms

Compare all five on the synthetic graph:

```sh
PYTHONPATH=src python3 -m smart_navigator \
  --dataset data/examples/synthetic_demo.json \
  --start gate --goal parking --algorithm all
```

Use `bfs`, `dfs`, `ucs`, `astar`, or `bidirectional` for one algorithm. A* is
the default. Results are JSON. Routing exit codes are `0` for found routes,
`1` for unreachable destinations, and `2` for invalid input.

Replan around a closure:

```sh
PYTHONPATH=src python3 -m smart_navigator \
  --dataset data/examples/synthetic_demo.json \
  --start gate --goal parking --algorithm astar --block library_parking
```

Repeat `--block EDGE_ID` for multiple closures. Add `--avoid-stairs` to remove
stair connections. Blocking `gate_junction` makes gate-to-parking unreachable.
These options apply only to the current run and never edit the dataset.

On the unchanged example, UCS/A* return **160 m over 4 edges**, while
BFS/bidirectional BFS return **170 m over 3 edges**. DFS returns a valid route
without a shortest-route guarantee. See [search behavior](docs/search.md) for
the shared Python API, result fields and metric definitions.

## Layout

```text
data/
  campuses.json              Campus selector and dataset paths
  campuses/e9.json           E-9 collection template
  campuses/h11.json          H-11 collection template
  examples/synthetic_demo.json  Invented development example
docs/dataset-format.md       Field definitions and collection workflow
src/smart_navigator/
  data.py                    Dataset validation and graph preparation
  __main__.py                Validation and search CLI
  algorithms/                Five from-scratch searches and shared result type
  visualization/             Next: 2D graph and 3D scene
  evaluation/                Next: timing, memory and comparison results
tests/                       Data, search correctness and CLI checks
report/                      Report requirements
outputs/                     Generated results (ignored by Git)
```

## Development order

1. Collect and validate E-9 locations and walkways; collect H-11 separately.
2. Completed: BFS, DFS, UCS, A* and bidirectional BFS with a common result type.
3. Completed: synthetic correctness, closure and unreachable-destination tests;
   repeat these checks when real campus data is available.
4. Add Streamlit controls, the required NetworkX/Matplotlib graph and Plotly 3D.
5. Run at least 10 fixed queries per completed campus, then export tables/plots.
6. Finish the IEEE LaTeX report, README, demo rehearsal and submission ZIP.

Target **25+ locations, 40+ unique connections and 10+ queries per completed
campus**. This is a conservative project target; the brief does not explicitly
require those minimums separately for multiple campuses. Complete E-9 first so
H-11 collection does not delay the required submission. A single physical
walkway stored in both directions counts as one connection.

## Academic and data notes

Use Python implementations of the core algorithms; library search functions may
serve only as comparison references. Cite map sources and measurements, exclude
restricted/security-sensitive locations, and document approximate distances.
Avoiding stairs alone does not establish wheelchair accessibility.

Every group member should contribute their own Git commits and understand the
whole project. Declare AI assistance in the final report. The initial scaffold,
dataset format, validation code, search algorithms and tests were prepared with Codex assistance; the
group must review and understand them before submission.
