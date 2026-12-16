"""Run Member 1 tests and deterministic synthetic CLI acceptance checks.

Usage: python scripts/verify_backend.py [--skip-tests]
No Git actions, dataset mutations or benchmark result files are produced.
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def cli_check(name, arguments, expected_exit, predicate=None):
    result = subprocess.run([sys.executable, "-m", "cli", *arguments], cwd=ROOT,
                            capture_output=True, text=True)
    if result.returncode != expected_exit:
        raise RuntimeError(f"{name}: expected exit {expected_exit}, got {result.returncode}\n{result.stderr}")
    if predicate is not None:
        payload = json.loads(result.stdout)
        if not predicate(payload):
            raise RuntimeError(f"{name}: unexpected response\n{result.stdout}")
    print(f"PASS: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-tests", action="store_true", help="Run CLI acceptance only; does not claim a test-suite run")
    args = parser.parse_args()
    if not args.skip_tests:
        tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "--ignore=tests/test_ui.py"], cwd=ROOT)
        if tests.returncode:
            return tests.returncode
    else:
        print("Test suite skipped; running synthetic CLI checks only.")
    try:
        base = ["--dataset", "data/examples/synthetic_demo.json", "--start", "gate", "--goal", "parking"]
        cli_check("five algorithms / weighted costs", [*base, "--algorithm", "all"], 0,
                  lambda rows: len(rows) == 5 and all(row["found"] for row in rows)
                  and {r["algorithm"]: r["distance_m"] for r in rows} ==
                  {"bfs": 170, "dfs": 250, "ucs": 160, "astar": 160, "bidirectional": 160})
        cli_check("CSV routing", ["--dataset", "data/examples/synthetic_csv", "--start", "gate",
                                  "--goal", "parking", "--algorithm", "bidirectional"], 0,
                  lambda rows: rows[0]["distance_m"] == 160)
        cli_check("closure detour", [*base, "--block", "library_parking"], 0,
                  lambda rows: rows[0]["distance_m"] == 170 and "library_parking" not in rows[0]["edge_ids"])
        cli_check("unreachable closure", [*base, "--block", "gate_junction"], 1,
                  lambda rows: not rows[0]["found"] and rows[0]["path"] == [] and rows[0]["distance_m"] is None)
        cli_check("invalid closure", [*base, "--block", "missing"], 2)
        cli_check("same endpoint", ["--dataset", "data/examples/synthetic_demo.json", "--start", "gate", "--goal", "gate"], 0,
                  lambda rows: rows[0]["distance_m"] == 0 and rows[0]["path"] == ["gate"])
        audit = ["--dataset", "data/examples/synthetic_alignment.json", "--audit"]
        cli_check("synthetic alignment audit", audit, 0,
                  lambda rows: rows[0]["passes_checks"] and rows[0]["status"] == "synthetic")
        cli_check("synthetic data remains below submission readiness", [*audit, "--require-ready"], 1,
                  lambda rows: bool(rows[0]["readiness_issues"]))
        access = ["--dataset", "data/examples/synthetic_accessibility.json", "--start", "lab_ground", "--goal", "lab_upper", "--require-step-free"]
        cli_check("declared step-free policy", access, 0, lambda rows: rows[0]["distance_m"] == 30)
        cli_check("blocked step-free alternative", [*access, "--block", "vertical_ramp"], 1,
                  lambda rows: not rows[0]["found"])
    except (RuntimeError, ValueError, KeyError, IndexError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("Synthetic backend acceptance passed. Real-data/model sign-off remains a team task.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
