"""Run from the project root with python -m scripts.validate_dataset."""

import csv
import json
import math
from datetime import date
from pathlib import Path

from core.agent import IMPLEMENTATIONS, NavigationAgent
from core.data_loader import load_campus
from core.validation import audit_campus


DATA = Path(__file__).resolve().parents[1] / "data" / "campuses" / "e9"


def main():
    campus = load_campus(DATA)
    report = audit_campus(campus)
    print(report.statistics)
    for issue in report.issues:
        print(issue.severity, issue.message)
    if not report.passes_checks:
        raise SystemExit(1)

    agent = NavigationAgent(campus)
    for query in campus.data["queries"]:
        results = [agent.plan(query["start"], query["goal"], algorithm=name)
                   for name in IMPLEMENTATIONS]
        if not all(result.found for result in results):
            raise SystemExit(f"Unreachable baseline query {query['id']}")
        costs = {result.algorithm: result.distance_m for result in results}
        if not all(math.isclose(costs[name], costs["ucs"]) for name in ("astar", "bidirectional")):
            raise SystemExit(f"Weighted costs disagree for {query['id']}")
        print(query["id"], query["start"], query["goal"], f"{costs['ucs']:.2f} m")

    with (DATA / "field_checks.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    checks = {row["edge_id"]: row for row in rows}
    if len(rows) != len(checks):
        raise SystemExit("Duplicate field check ID")
    flagged = [row["edge_id"] for row in rows if row["outline_review"].strip()]
    print("Traces requiring building review:", ", ".join(flagged))
    pending = []
    for edge in campus.data["edges"]:
        row = checks.get(edge["id"], {})
        if (row.get("status") != "Verified" or row.get("source") != edge["from"]
                or row["two_way"].lower() != "yes" or not row["evidence"].strip()
                or not row["checked_on"] or edge["id"] in flagged
                or row.get("destination") != edge["to"]
                or row.get("stairs", "").lower() != str(edge["stairs"]).lower()
                or row.get("accessibility") != edge["accessibility"]
                or not math.isclose(float(row["field_m"] or 0), edge["distance_m"])):
            pending.append(edge["id"])
        else:
            date.fromisoformat(row["checked_on"])
    with (DATA / "building_dimensions.csv").open(encoding="utf-8", newline="") as handle:
        buildings = list(csv.DictReader(handle))
    models = {model["id"]: model for model in campus.data["buildings"]}
    for building in buildings:
        if building["footprint_xy_m"] and building["height_m"]:
            key = building["building_id"]
            model = models.get(key)
            if (not model or model["footprint_m"] != json.loads(building["footprint_xy_m"])
                    or model["height_m"] != float(building["height_m"])):
                raise SystemExit(f"Building register and model disagree for {key}")
    print("Mapped outlines:", sum(bool(b["footprint_xy_m"]) for b in buildings))
    print("Missing heights:", sum(not b["height_m"] for b in buildings))
    print("Edges awaiting field confirmation or reconciliation:", len(pending))
    for issue in report.readiness_issues:
        print(issue)
    if campus.data["status"] == "collected" and (pending or report.readiness_issues):
        raise SystemExit("Collected status conflicts with outstanding checks.")


if __name__ == "__main__":
    main()
