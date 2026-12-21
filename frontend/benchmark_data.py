"""Read the committed E-9 run without invoking the benchmark writer."""
import json
from pathlib import Path

import pandas as pd

from algorithms import ALGORITHMS


RESULTS = Path(__file__).resolve().parents[1] / "results"
METRICS = {
    "path_cost_m": "Path cost (m)",
    "nodes_expanded": "Expanded nodes",
    "time_median_ms": "Median search time (ms)",
    "memory_peak_kib": "Peak Python allocation (KiB)",
}


def load_run(root):
    info = json.loads((root / "run_info.json").read_text(encoding="utf-8"))
    rows = pd.read_csv(root / "benchmark_results.csv")
    summary = pd.read_csv(root / "algorithm_comparison.csv")
    required = {"generated_utc", "python", "platform", "warmup", "repeats", "queries",
                "runs", "algorithms", "campus_id", "dataset_status"}
    if not isinstance(info, dict) or not required.issubset(info):
        raise ValueError("Incomplete run metadata")
    if any(type(info[key]) is not int or info[key] < 0
           for key in ("runs", "queries", "warmup", "repeats")):
        raise ValueError("Invalid run counts")
    if not {"algorithm", "query_id", "campus_id", "dataset_status", "found", "blocked_edges",
            "start", "goal", "verification", "avoid_stairs", "require_step_free",
            *METRICS}.issubset(rows.columns) or "algorithm" not in summary:
        raise ValueError("Missing benchmark columns")
    algorithms = set(ALGORITHMS)
    if (info["campus_id"] != "e9" or set(info["algorithms"]) != algorithms
            or set(rows.campus_id) != {"e9"} or set(rows.dataset_status) != {info["dataset_status"]}
            or set(rows.algorithm) != algorithms or set(summary.algorithm) != algorithms
            or summary.algorithm.duplicated().any() or rows.query_id.isna().any()
            or rows.duplicated(["query_id", "algorithm"]).any()
            or len(rows) != info["runs"] or rows.query_id.nunique() != info["queries"]
            or len(rows) != info["queries"] * len(algorithms)):
        raise ValueError("Inconsistent scenario or algorithm coverage")
    for frame, columns in [(rows, METRICS), (summary, ["mean_" + key for key in METRICS])]:
        for key in columns:
            frame[key] = pd.to_numeric(frame[key], errors="raise")
            if (frame[key] < 0).any() or frame[key].isin([float("inf")]).any():
                raise ValueError(f"Invalid {key}")
    if (rows.found.dtype != bool or rows[["start", "goal", "verification",
                                          "avoid_stairs", "require_step_free"]].isna().any().any()
            or rows.loc[~rows.found, "path_cost_m"].notna().any()):
        raise ValueError("Invalid route or verification status")
    counts = rows.assign(failed=rows.verification.astype(str).str.startswith("FAIL")).groupby(
        "algorithm").agg(queries=("found", "size"), routes_found=("found", "sum"),
                         verification_failures=("failed", "sum"))
    for name in counts:
        if name not in summary or not summary[name].eq(summary.algorithm.map(counts[name])).all():
            raise ValueError(f"Inconsistent summary: {name}")
    return info, rows, summary
