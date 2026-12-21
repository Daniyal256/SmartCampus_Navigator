"""Run all five search algorithms on every benchmark scenario and save results.

Usage (from the repository root):

    python -m evaluation.benchmark
    python -m evaluation.benchmark --dataset <member2 bundle or json> --scenarios <csv>

Outputs (default ``results/``):
    benchmark_results.csv        one row per (scenario, algorithm), with verification
    algorithm_comparison.csv     one row per algorithm
    algorithm_comparison.md/.tex comparison table for README / IEEE report
    report_macros.tex            numbers used in the report prose (auto-updating)
    tables/*_by_query.csv        per-query pivot of each of the four metrics
    charts/*.png                 four metric charts + overview (see evaluation.charts)
    run_info.json                environment, settings and dataset identity

Exit status is 1 if any route fails independent verification.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from algorithms import ALGORITHMS
from core.data_loader import load_campus

from . import comparison
from .metrics import load_scenarios, measure, scenarios_from_campus

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "data" / "campuses" / "e9"
SCENARIO_DIR = ROOT / "evaluation" / "scenarios"
METRIC_TABLES = ("path_cost_m", "nodes_expanded", "time_median_ms", "memory_peak_kib")
MIN_QUERIES = 10


def run(campus, scenarios, algorithms=ALGORITHMS, *, repeats=30, warmup=3, progress=None):
    """Measure and verify every (scenario, algorithm) pair. Returns benchmark rows."""
    rows = []
    for scenario in scenarios:
        for algorithm in algorithms:
            measurement = measure(campus, scenario, algorithm, repeats=repeats, warmup=warmup)
            row = {"campus_id": campus.data["campus_id"], "dataset_status": campus.data["status"]}
            row.update(measurement.row())
            row.update(comparison.verify(campus, measurement))
            rows.append(row)
            if progress:
                progress(row)
    return rows


def write_outputs(rows, out_dir, *, campus, scenarios_path, settings, charts=True):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    comparison.write_csv(out_dir / "benchmark_results.csv", rows)
    summary = comparison.summarize(rows)
    comparison.write_csv(out_dir / "algorithm_comparison.csv", summary)
    for metric in METRIC_TABLES:
        comparison.write_csv(out_dir / "tables" / f"{metric}_by_query.csv", comparison.pivot(rows, metric))
    status = campus.data["status"]
    label = comparison.data_label(status)
    caption = "Algorithm comparison on {}{} ({} queries)".format(
        comparison.esc_latex(campus.data["name"]), label, len({r["query_id"] for r in rows}))
    (out_dir / "algorithm_comparison.tex").write_text(
        comparison.latex_summary(summary, caption, "tab:algorithm-comparison"), encoding="utf-8")
    notes = {
        "synthetic": "> **Synthetic data.** These figures come from an invented campus layout and must not be "
                     "reported as Air University measurements.\n\n",
        "template": "> **Draft data.** Walking links and lengths are unverified candidates pending the field "
                    "survey; stairs/accessibility are placeholders. Report these as simulation results.\n\n",
    }
    (out_dir / "algorithm_comparison.md").write_text(
        f"# Algorithm comparison - {campus.data['name']}\n\n{notes.get(status, '')}"
        + comparison.markdown_summary(summary)
        + "\n\nCost ratio = route cost / independent NetworkX shortest cost (1.0 = shortest). "
          "Time = mean over queries of the per-query median search time. "
          "Memory = tracemalloc peak Python allocations during search.\n", encoding="utf-8")
    info = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "campus_id": campus.data["campus_id"], "campus_name": campus.data["name"],
        "dataset_status": campus.data["status"],
        "locations": len(campus.nodes), "connections": len(campus.data["edges"]),
        "scenarios_file": str(scenarios_path) if scenarios_path else "dataset test queries",
        "queries": len({r["query_id"] for r in rows}), "runs": len(rows),
        "python": platform.python_version(), "implementation": platform.python_implementation(),
        "platform": platform.platform(), "processor": platform.processor() or platform.machine(),
        **settings,
    }
    (out_dir / "run_info.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    (out_dir / "report_macros.tex").write_text(comparison.latex_macros(summary, info), encoding="utf-8")
    if charts:
        from .charts import make_all
        make_all(rows, out_dir / "charts", title_suffix=label)
    return summary


def default_scenarios_path(campus):
    candidate = SCENARIO_DIR / f"{campus.data['campus_id']}.csv"
    return candidate if candidate.exists() else None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark the five campus search algorithms.")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET), help="campus JSON or CSV bundle")
    parser.add_argument("--scenarios", help="scenario CSV (default: evaluation/scenarios/<campus_id>.csv, "
                                            "else the dataset's test queries)")
    parser.add_argument("--out", default=str(ROOT / "results"))
    parser.add_argument("--repeats", type=int, default=30, help="timed runs per (query, algorithm)")
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--algorithms", nargs="+", choices=ALGORITHMS, default=list(ALGORITHMS))
    parser.add_argument("--no-charts", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    campus = load_campus(args.dataset)
    scenarios_path = Path(args.scenarios) if args.scenarios else default_scenarios_path(campus)
    scenarios = load_scenarios(scenarios_path, campus) if scenarios_path else scenarios_from_campus(campus)
    if len(scenarios) < MIN_QUERIES:
        print(f"WARNING: only {len(scenarios)} queries; the assignment requires at least {MIN_QUERIES}.",
              file=sys.stderr)
    if campus.data["status"] != "collected":
        print(f"NOTE: dataset status is '{campus.data['status']}' - results are not verified campus measurements.",
              file=sys.stderr)

    def progress(row):
        if not args.quiet:
            cost = "no route" if row["path_cost_m"] is None else f"{row['path_cost_m']:.1f} m"
            print(f"{row['query_id']:>5} {row['algorithm']:<13} {cost:>10}  "
                  f"exp={row['nodes_expanded']:>3}  t={row['time_median_ms'] * 1000:8.2f} us  "
                  f"mem={row['memory_peak_kib']:7.2f} KiB  {row['verification']}")

    rows = run(campus, scenarios, args.algorithms, repeats=args.repeats, warmup=args.warmup, progress=progress)
    summary = write_outputs(rows, args.out, campus=campus, scenarios_path=scenarios_path,
                            settings={"repeats": args.repeats, "warmup": args.warmup,
                                      "algorithms": args.algorithms},
                            charts=not args.no_charts)
    print("\n" + comparison.markdown_summary(summary))
    failures = sum(r["verification_failures"] for r in summary)
    print(f"\n{len(rows)} runs written to {args.out}; verification failures: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
