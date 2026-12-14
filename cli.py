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
    parser.add_argument("--start", help="Start location ID (requires --dataset and --goal)")
    parser.add_argument("--goal", help="Destination location ID")
    parser.add_argument("--algorithm", choices=(*ALGORITHMS, "all"), default="astar")
    parser.add_argument("--block", action="append", default=[], metavar="EDGE_ID", help="Repeat for multiple closures")
    parser.add_argument("--avoid-stairs", action="store_true")
    args = parser.parse_args()
    routing = args.start is not None or args.goal is not None
    if routing and (args.dataset is None or args.start is None or args.goal is None):
        parser.error("Routing requires --dataset, --start and --goal")
    if routing and args.require_ready:
        parser.error("Use --require-ready separately from route searches")
    if not routing and (args.block or args.avoid_stairs or args.algorithm != "astar"):
        parser.error("Search options require --dataset, --start and --goal")
    try:
        if routing:
            campus = load_campus(args.dataset)
            selected = ALGORITHMS if args.algorithm == "all" else (args.algorithm,)
            results = [search(campus, args.start, args.goal, algorithm=algorithm,
                              blocked_edges=args.block, avoid_stairs=args.avoid_stairs)
                       for algorithm in selected]
            print(json.dumps([result.to_dict() for result in results], indent=2, allow_nan=False))
            return 0 if all(result.found for result in results) else 1
        campuses = [load_campus(args.dataset)] if args.dataset else list(load_catalog(args.catalog).values())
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
