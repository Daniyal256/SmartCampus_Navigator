import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from algorithms import ALGORITHMS
from evaluation.comparison import summarize
from frontend.benchmark_data import RESULTS, load_run
from frontend.campus_data import load_e9
from frontend.comparison import live_rows


class ComparisonTests(TestCase):
    def test_endpoint_metrics(self):
        campus, _ = load_e9()
        for goal in ("N01", "N03"):
            rows = live_rows(campus, dict(start="N01", goal=goal))
            values = rows[["path_cost_m", "hops", "nodes_expanded"]]
            self.assertTrue(rows.found.all())
            if goal == "N01":
                self.assertTrue(values.eq(0).all().all())
            else:
                self.assertTrue(values.gt(0).all().all())
                self.assertEqual(rows.loc[rows.algorithm == "astar", "path_cost_m"].item(), 77.244)

    def test_live_conditions(self):
        campus, _ = load_e9()
        request = dict(start="N01", goal="N05", blocked_edges=("E05", "E31"),
                       avoid_stairs=True, require_step_free=False)
        from frontend.planner import search
        with patch("frontend.comparison.search", wraps=search) as run:
            rows = live_rows(campus, request)
        self.assertEqual(set(rows.algorithm), set(ALGORITHMS))
        self.assertEqual(run.call_count, 5)
        for call in run.call_args_list:
            self.assertEqual(call.args[2], request)
        self.assertTrue(rows.found.all())
        self.assertNotIn("memory_peak_kib", rows)
        request["require_step_free"] = True
        rows = live_rows(campus, request)
        self.assertFalse(rows.found.any())
        self.assertTrue(rows.path_cost_m.isna().all())

    def test_saved_results(self):
        info, rows, summary = load_run(RESULTS)
        self.assertEqual((len(rows), info["queries"]), (90, 18))
        self.assertEqual(set(rows.algorithm), set(ALGORITHMS))
        self.assertEqual(len(rows[~rows.found]), 15)
        self.assertTrue(rows.loc[~rows.found, "path_cost_m"].isna().all())
        self.assertTrue((rows.loc[rows.query_id == "E01", "path_cost_m"] == 0).all())
        rebuilt = pd.DataFrame(summarize(rows.to_dict("records")))
        pd.testing.assert_frame_equal(summary, rebuilt, check_dtype=False)

    def test_bad_files_and_missing_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(OSError):
                load_run(root)
            for name in ("benchmark_results.csv", "algorithm_comparison.csv", "run_info.json"):
                (root / name).write_bytes((RESULTS / name).read_bytes())
            path = root / "benchmark_results.csv"
            rows = pd.read_csv(path)
            rows.loc[0, "memory_peak_kib"] = None
            rows.to_csv(path, index=False)
            self.assertTrue(pd.isna(load_run(root)[1].memory_peak_kib.iloc[0]))
            rows.iloc[1:].to_csv(path, index=False)
            with self.assertRaises(ValueError):
                load_run(root)
            (root / "run_info.json").write_text("{")
            with self.assertRaises(ValueError):
                load_run(root)

    def test_views(self):
        app = AppTest.from_file(str(RESULTS.parent / "app.py"), default_timeout=20).run()
        app.selectbox(key="goal").set_value("N05")
        app.multiselect(key="blocked").set_value(["E05"])
        app.segmented_control[0].set_value("Live comparison").run()
        self.assertEqual(len(app.dataframe[0].value), 5)
        order = app.dataframe[0].value.Algorithm.tolist()
        self.assertTrue(app.get("plotly_chart"))
        self.assertIn(146.23, app.dataframe[0].value["Path cost (m)"].tolist())
        app.radio(key="policy").set_value("Strict step-free").run()
        self.assertFalse(app.get("plotly_chart"))
        self.assertTrue((app.dataframe[0].value.Route == "Unreachable").all())
        app.segmented_control[0].set_value("Saved benchmarks").run()
        self.assertEqual(order, app.dataframe[0].value.Algorithm.tolist())
        app.selectbox(key="scenario").set_value("E01").run()
        import json
        chart = json.loads(app.get("plotly_chart")[0].proto.spec)
        self.assertEqual(chart["layout"]["yaxis"]["range"], [0, 1])
        self.assertEqual(chart["data"][0]["y"], [0] * 5)
        self.assertEqual(len(app.dataframe[0].value), 5)
        app.multiselect(key="filters").set_value(["astar", "ucs"])
        app.selectbox(key="scenario").set_value("B02").run()
        self.assertEqual(len(app.dataframe[0].value), 2)
        self.assertFalse(app.get("plotly_chart"))
        app.selectbox(key="saved_metric").set_value("memory_peak_kib").run()
        self.assertTrue(app.get("plotly_chart"))
        self.assertFalse(app.exception)
        with patch("frontend.comparison.load_run", side_effect=ValueError("invalid")):
            app.run()
            self.assertTrue(app.error)
            self.assertFalse(app.dataframe)
        app.segmented_control[0].set_value("Route planner").run()
        self.assertEqual(app.multiselect(key="blocked").value, ["E05"])
        self.assertFalse(app.exception)
