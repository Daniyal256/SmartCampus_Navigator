"""Member 3 metric measurement: path cost, expanded nodes, time and memory.

Measurement boundaries (state these alongside every table/chart):

* Path cost       - sum of route edge weights in metres (``SearchResult.distance_m``).
* Expanded nodes  - ``SearchResult.nodes_expanded``: neighbour-processing events.
                    Bidirectional search counts each direction separately, so we
                    also record the number of *unique* expanded locations.
* Execution time  - ``time.perf_counter()`` around the algorithm function only
                    (search + parent reconstruction) on a graph prepared once,
                    after warm-up runs, repeated ``repeats`` times. Median is the
                    headline figure. Graph filtering, loading and serialisation
                    are excluded - the same boundary as ``SearchResult.elapsed_s``.
                    End-to-end ``NavigationAgent.plan()`` time is recorded
                    separately and labelled as such.
* Memory          - ``tracemalloc`` peak *Python allocations* during one
                    separate (untimed) call of the algorithm function, relative
                    to the allocations already live before the call. It is not
                    process RSS. Timing never runs while tracemalloc is active.
"""

from __future__ import annotations

import csv
import statistics
import tracemalloc
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

from core.agent import IMPLEMENTATIONS, NavigationAgent
from core.coordinates import node_position

TRUE_WORDS = {"true", "1", "yes"}
FALSE_WORDS = {"false", "0", "no", ""}


@dataclass(frozen=True)
class Scenario:
    """One benchmark query: endpoints plus the request's filter settings."""
    query_id: str
    start: str
    goal: str
    blocked_edges: tuple[str, ...] = ()
    avoid_stairs: bool = False
    require_step_free: bool = False
    category: str = "base"
    notes: str = ""

    def request_kwargs(self):
        return {"blocked_edges": self.blocked_edges, "avoid_stairs": self.avoid_stairs,
                "require_step_free": self.require_step_free}


def _bool(value, where):
    text = (value or "").strip().lower()
    if text in TRUE_WORDS:
        return True
    if text in FALSE_WORDS:
        return False
    raise ValueError(f"{where}: expected true/false, got {value!r}")


def load_scenarios(path, campus):
    """Read a scenario CSV and check every ID against the campus.

    Columns: query_id,start,goal[,blocked_edges,avoid_stairs,require_step_free,category,notes].
    ``blocked_edges`` is a semicolon-separated list of edge IDs.
    """
    nodes = campus.nodes
    edge_ids = {edge["id"] for edge in campus.data["edges"]}
    scenarios, seen = [], set()
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        for line, row in enumerate(csv.DictReader(handle), start=2):
            where = f"{path}:{line}"
            query_id = (row.get("query_id") or "").strip()
            if not query_id or query_id in seen:
                raise ValueError(f"{where}: query_id missing or duplicated")
            seen.add(query_id)
            start, goal = row["start"].strip(), row["goal"].strip()
            for node in (start, goal):
                if node not in nodes:
                    raise ValueError(f"{where}: unknown location {node!r}")
            blocked = tuple(part.strip() for part in (row.get("blocked_edges") or "").split(";") if part.strip())
            unknown = set(blocked) - edge_ids
            if unknown:
                raise ValueError(f"{where}: unknown blocked edges {sorted(unknown)}")
            scenarios.append(Scenario(
                query_id, start, goal, blocked,
                _bool(row.get("avoid_stairs"), where), _bool(row.get("require_step_free"), where),
                (row.get("category") or "base").strip(), (row.get("notes") or "").strip(),
            ))
    if not scenarios:
        raise ValueError(f"{path}: no scenarios")
    return scenarios


def scenarios_from_campus(campus):
    """Fallback: the dataset's own test queries without filters."""
    return [Scenario(q["id"], q["start"], q["goal"], notes=q.get("notes", ""))
            for q in campus.data["queries"]]


@dataclass
class Measurement:
    scenario: Scenario
    algorithm: str
    result: object                      # SearchResult from NavigationAgent.plan
    times_s: list = field(default_factory=list)
    plan_times_s: list = field(default_factory=list)
    memory_peak_bytes: int = 0

    def row(self):
        r, s = self.result, self.scenario
        times_ms = [t * 1000 for t in self.times_s]
        plan_ms = [t * 1000 for t in self.plan_times_s]
        return {
            "query_id": s.query_id, "category": s.category,
            "start": s.start, "goal": s.goal,
            "blocked_edges": ";".join(s.blocked_edges),
            "avoid_stairs": s.avoid_stairs, "require_step_free": s.require_step_free,
            "algorithm": self.algorithm, "found": r.found,
            "path_cost_m": round(r.distance_m, 3) if r.found else None,
            "hops": r.hops,
            "nodes_expanded": r.nodes_expanded,
            "unique_nodes_expanded": len(set(r.expanded_order)),
            "time_median_ms": round(statistics.median(times_ms), 6),
            "time_mean_ms": round(statistics.fmean(times_ms), 6),
            "time_std_ms": round(statistics.stdev(times_ms), 6) if len(times_ms) > 1 else 0.0,
            "time_min_ms": round(min(times_ms), 6),
            "plan_median_ms": round(statistics.median(plan_ms), 6),
            "timing_repeats": len(times_ms),
            "memory_peak_kib": round(self.memory_peak_bytes / 1024, 3),
            "path": " > ".join(r.path),
        }


def _peak_allocation(fn, args):
    """Peak traced bytes allocated by one call, relative to the pre-call level."""
    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        baseline, _ = tracemalloc.get_traced_memory()
        fn(*args)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        if not was_tracing:
            tracemalloc.stop()
    return max(0, peak - baseline)


def measure(campus, scenario, algorithm, *, repeats=30, warmup=3, memory_runs=3):
    """Measure one algorithm on one scenario. Returns a Measurement."""
    if repeats < 1:
        raise ValueError("repeats must be at least 1")
    agent = NavigationAgent(campus)
    kwargs = scenario.request_kwargs()
    result = agent.plan(scenario.start, scenario.goal, algorithm=algorithm, **kwargs)

    # Prepare inputs exactly as the agent does, once, outside the timed region.
    graph = campus.adjacency(**kwargs)
    positions = {key: node_position(node) for key, node in campus.nodes.items()}
    fn = IMPLEMENTATIONS[algorithm]
    args = (graph, scenario.start, scenario.goal, positions)

    path, _, expanded = fn(*args)
    if tuple(path) != result.path or tuple(expanded) != result.expanded_order:
        raise RuntimeError(f"{algorithm} {scenario.query_id}: direct call disagrees with agent result")

    for _ in range(warmup):
        fn(*args)
    times = []
    for _ in range(repeats):
        began = perf_counter()
        fn(*args)
        times.append(perf_counter() - began)

    plan_times = []
    for _ in range(max(5, repeats // 3)):
        began = perf_counter()
        agent.plan(scenario.start, scenario.goal, algorithm=algorithm, **kwargs)
        plan_times.append(perf_counter() - began)

    # Memory measured separately; take the median of a few traced runs.
    peaks = sorted(_peak_allocation(fn, args) for _ in range(max(1, memory_runs)))
    return Measurement(scenario, algorithm, result, times, plan_times, peaks[len(peaks) // 2])
