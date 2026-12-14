import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SearchCliTests(unittest.TestCase):
    def run_cli(self, *args):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        return subprocess.run(
            [sys.executable, "-m", "smart_navigator", "--dataset",
             str(ROOT / "data/examples/synthetic_demo.json"), *args],
            cwd=ROOT, env=env, capture_output=True, text=True,
        )

    def test_all_algorithms_emit_json_results(self):
        result = self.run_cli("--start", "gate", "--goal", "parking", "--algorithm", "all")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(result.stdout)
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row["found"] for row in rows))
        by_name = {row["algorithm"]: row for row in rows}
        self.assertEqual(by_name["astar"]["distance_m"], 160)
        self.assertEqual(by_name["bidirectional"]["hops"], 3)

    def test_unreachable_result_is_json_with_exit_one(self):
        result = self.run_cli("--start", "gate", "--goal", "parking", "--block", "gate_junction")
        self.assertEqual(result.returncode, 1, result.stderr)
        row = json.loads(result.stdout)[0]
        self.assertFalse(row["found"])
        self.assertEqual(row["path"], [])
        self.assertIsNone(row["distance_m"])

    def test_repeated_closures_and_stairs_filter(self):
        result = self.run_cli("--start", "cafe", "--goal", "library", "--avoid-stairs",
                              "--block", "ramp_library", "--block", "library_parking")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertFalse(json.loads(result.stdout)[0]["found"])

    def test_bad_route_requests_fail_clearly(self):
        for args in [("--start", "gate"),
                     ("--start", "typo", "--goal", "parking"),
                     ("--start", "gate", "--goal", "parking", "--block", "typo"),
                     ("--algorithm", "all")]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2)
                self.assertTrue(result.stderr)
                self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
