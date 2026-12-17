# Repository Guidelines

## Project Structure

- `cli.py` provides campus validation and route search. `algorithms/` implements BFS, DFS, UCS, A*, and weighted bidirectional Dijkstra behind `algorithms.search`.
- `core/` owns the weighted graph, dataset loading and validation, accessibility filters, navigation agent, and integration result format. Check `docs/search.md` and `docs/backend-integration.md` before changing public interfaces.
- `data/campuses/` contains the E-9 and H-11 collection templates. Use the synthetic JSON and CSV fixtures in `data/examples/` for reproducible examples. Dataset schemas live in `docs/`, and LaTeX sources live in `report/`.
- `tests/` contains backend and CLI tests. `scripts/verify_backend.py` runs the suite and deterministic CLI acceptance checks.

## Build, Test, and Development

Run commands from the repository root. Use Python 3.12 for team integration and preserve Python 3.9 compatibility in the backend.

```sh
python -m venv .venv
python -m pip install -e ".[test]"
python -m pytest -q
python -m cli --dataset data/examples/synthetic_demo.json --start gate --goal parking --algorithm all
python scripts/verify_backend.py
```

Activate `.venv` after creating it. The editable install adds pytest and the `smart-navigator` entry point. The CLI example compares all five algorithms using the same synthetic route.

## Coding Style and Testing

Use four spaces, `snake_case` for modules and functions, and `PascalCase` for classes. Follow nearby code and reuse shared helpers and `SearchResult`. Keep the backend free of third-party runtime dependencies. The project configures pytest and has no configured formatter, linter, or coverage threshold.

Add regression cases to the relevant `tests/test_*.py` module using `unittest.TestCase` and `test_` method names. For focused checks, run `python -m pytest tests/test_cli.py -q`. Exercise invalid inputs, unreachable routes, or closure and accessibility behavior when the change affects them.

## Commits and Pull Requests

Use short, imperative commit subjects, such as `Add validated campus CSV loading and query ingestion`. Make genuine individual commits. In pull requests, summarize the change and verification commands, link related issues when available, and flag dataset or consumer contract changes. Coordinate pushes and final merges with the repository owner.
