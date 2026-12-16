# Member 1 viva guide

Use these notes to explain the code in your own words. Read each named module
and reproduce the synthetic examples; memorizing answers is not a substitute
for understanding implementation and limitations.

1. **Where is the AI?** This is classical goal-based search. A state is a location,
   the goal is the selected destination, and graph transitions define walking
   actions. No trained neural network or training dataset is required.
2. **Why a weighted graph?** Walking connections have different metre costs.
   Geometry alone does not allow a user to cross a wall or garden. See graph.py.
3. **Why are connections undirected?** The current contract assumes walkways can
   be traversed in both directions. Store each physical pair once. One-way paths
   would need a deliberate directed-graph extension, especially for bidirectional search.
4. **What does BFS optimize?** Hop count. The demo's three-edge route costs 170 m,
   while the four-edge weighted optimum costs 160 m. Explain that difference.
5. **Does DFS return the shortest route?** No. It explores using a stack and finds
   a valid route if reachable. Its output depends on adjacency order.
6. **How does UCS work?** Pop the lowest cumulative cost, relax neighbors, replace
   cheaper parent chains and ignore stale heap entries. Stop on goal selection,
   not first discovery. Inspect algorithms/_common.py and ucs.py.
7. **What changes for A*?** The heap priority is g+h instead of g. The shared
   relaxation code remains the same. Ties use insertion counters.
8. **Why is h admissible?** Every walking edge is at least its 3D straight-line
   length. The triangle inequality makes the straight line to the goal a lower
   bound on any remaining route. Loading rejects conflicting data.
9. **What is the bidirectional stopping rule?** Maintain the best complete cost
   and stop when valid forward/backward frontier minima sum to at least that cost.
   A first meeting might be expensive. Remove stale entries before using minima.
10. **Why count nodes per direction?** The metric counts actual neighbor-processing
    events. Bidirectional expansion in each direction is work, even on the same ID.
11. **How do you reconstruct a path?** Parent records keep previous node and edge ID.
    Reverse the parent chain; bidirectional search joins two chains at its meeting.
12. **How are closures restored?** Every call receives the complete current closure
    set and constructs fresh adjacency. Reopening means removing an ID from the next
    request. Nothing is stored as permanent closure state in the campus or agent.
13. **What does avoid_stairs mean?** Remove stair edges. Unknown-access non-stair
    edges remain. require_step_free is stricter and uses only declared verified
    non-stair edges. Neither option physically verifies accessibility.
14. **What happens on errors/no route?** Unknown or malformed requests raise errors.
    Known unreachable endpoints return found=false with empty routes and null cost.
    Same-endpoint requests return zero cost after filter validation.
15. **How does CSV loading stay consistent?** It normalizes metadata, locations,
    connections and queries into the same Campus contract used by JSON. It validates
    headers, types, provenance, duplicate pairs and references before search.
16. **How do floors work?** Elevation is metric z; floor is a label. Explicit stairs,
    ramp or elevator connections define valid transitions. Floor labels cannot
    supply heights or create connections automatically.
17. **Does model scaling affect walking cost?** No. The graph stays in metres.
    Alignment transforms only the exported display coordinates. Check independent
    model anchors before claiming real overlay accuracy.
18. **How is correctness tested?** A separate test-only Floyd-Warshall oracle checks
    weighted costs/hops. Tests also exercise closures, floors, CSV parity, policies,
    stale priorities, error cases and consumer serialization on invented fixtures.
19. **What is actually timed/measured?** SearchResult timing covers search, tracing
    and reconstruction. Loading, filtering and geometry export are excluded. The
    adapter does not measure memory. Member 3 owns repeated experiments.
20. **What remains before final submission?** Measured data acceptance, actual model
    alignment, real benchmark tables/plots, team integration and the combined IEEE
    report. Explain your own code and acknowledge AI assistance and actual authorship.

Useful rehearsal commands:

```sh
.venv/bin/python scripts/verify_backend.py
.venv/bin/python -m cli --dataset data/examples/synthetic_demo.json --start gate --goal parking --algorithm all
.venv/bin/python -m cli --dataset data/examples/synthetic_alignment.json --audit
```
