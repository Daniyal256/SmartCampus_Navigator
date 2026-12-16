"""Validate campus data or run from-scratch route searches."""

import argparse
import json
import sys
from pathlib import Path

from core.data_loader import load_campus, load_catalog
from algorithms import ALGORITHMS, search


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("data/campuses.json"))
    parser.add_argument("--dataset", type=Path, help="JSON file or CSV bundle directory instead of the catalog")
    parser.add_argument("--require-ready", action="store_true", help="Fail if assignment targets are unmet")
    parser.add_argument("--audit", action="store_true", help="Emit a JSON coordinate, floor and connectivity audit")
    parser.add_argument("--coordinate-tolerance-m", type=float, default=1.0, help="Audit local/geographic tolerance in metres")
    parser.add_argument("--alignment-tolerance", type=float, default=0.25, help="Audit anchor tolerance in model units")
    parser.add_argument("--start", help="Start location ID (requires --dataset and --goal)")
    parser.add_argument("--goal", help="Destination location ID")
    parser.add_argument("--algorithm", choices=(*ALGORITHMS, "all"), default="astar")
    parser.add_argument("--block", action="append", default=[], metavar="EDGE_ID", help="Repeat for multiple closures")
    parser.add_argument("--avoid-stairs", action="store_true")
    parser.add_argument("--require-step-free", action="store_true", help="Use only non-stair edges declared verified_step_free")
    args = parser.parse_args()
    routing = args.start is not None or args.goal is not None
    if routing and (args.dataset is None or args.start is None or args.goal is None):
        parser.error("Routing requires --dataset, --start and --goal")
    if routing and args.require_ready:
        parser.error("Use --require-ready separately from route searches")
    if routing and args.audit:
        parser.error("Use --audit separately from route searches")
    if not args.audit and (args.coordinate_tolerance_m != 1.0 or args.alignment_tolerance != 0.25):
        parser.error("Tolerance options require --audit")
    if not routing and (args.block or args.avoid_stairs or args.require_step_free or args.algorithm != "astar"):
        parser.error("Search options require --dataset, --start and --goal")
    try:
        if routing:
            campus = load_campus(args.dataset)
            selected = ALGORITHMS if args.algorithm == "all" else (args.algorithm,)
            results = [search(campus, args.start, args.goal, algorithm=algorithm,
                              blocked_edges=args.block, avoid_stairs=args.avoid_stairs,
                              require_step_free=args.require_step_free)
                       for algorithm in selected]
            print(json.dumps([result.to_dict() for result in results], indent=2, allow_nan=False))
            return 0 if all(result.found for result in results) else 1
        campuses = [load_campus(args.dataset)] if args.dataset else list(load_catalog(args.catalog).values())
        if args.audit:
            from core.validation import audit_campus
            reports = [audit_campus(campus, coordinate_tolerance_m=args.coordinate_tolerance_m,
                                   alignment_tolerance=args.alignment_tolerance) for campus in campuses]
            print(json.dumps([report.to_dict() for report in reports], indent=2, allow_nan=False))
            failed = any(not report.passes_checks or (args.require_ready and report.readiness_issues)
                         for report in reports)
            return 1 if failed else 0
        unready = False
        for campus in campuses:
            data = campus.data
            print(f"{data['name']} [{data['status']}]: {len(data['nodes'])} locations, "
                  f"{len(data['edges'])} connections, {len(data['queries'])} queries, "
                  f"{len(campus.connected_components())} components")
            issues = campus.readiness_issues()
            unready = unready or bool(issues)
            for issue in issues:
                print(f"  TODO: {issue}")
        return 1 if args.require_ready and unready else 0
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
