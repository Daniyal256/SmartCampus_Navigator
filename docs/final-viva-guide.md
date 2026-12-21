# Smart Campus Navigator · G-01 viva guide

## Two-minute introduction

Imagine you can see C Block from Futsal Ground. If the closest walkway is closed, how far must you walk around the pitch? Our project turns that question into a search problem. The goal is to explain the route and the evidence behind it.

We started with a numbered sketch, Google Maps pins and distance readings, then traced candidate walks from imagery. The E-9 graph has 25 destinations and 24 junctions. Each of 63 links stores a positive distance in metres. The 228 trace samples describe bends between decision points. A campus user confirmed that the E63 link exists. Its position and length remain estimates.

The Python agent first removes unavailable links in both directions. Five searches can then answer exactly the same request. Our default A* adds straight-line distance to cost so far. On 18 scenarios it averaged about ten expansions against twenty-one for uniform-cost search. Both returned minimum costs for all 15 reachable requests. We checked these outcomes independently with NetworkX.

The same result drives a labelled 2D graph and a textured campus built in Blender. A user can see which link closed, what changed and how much distance the detour adds. We can demonstrate that now with E63.

The most important limitation is evidence. Thirteen links intersect mapped outlines and none has verified step-free status. A shortest path in this graph remains a simulation. A physical survey is the next step.

## Three-minute demonstration

1. Start the [application](../README.md). Show N01 → N03 with A* at 77.244 m. Open route details.
2. Select N19 → N21 and **Fit route**. E63 gives one hop at 57.544 m. Close it. Point out the dashed red link and four blue links totaling 108.679 m. The increase is 51.135 m.
3. Also close E48. The line disappears. Reopen all paths and confirm 57.544 m. Reverse the endpoints. Set both to N21 for zero cost.
4. Restore distinct endpoints and try strict step-free. Explain unknown access. Return to Standard.
5. Switch between 2D and 3D, show labels and transparency. In Live comparison try A Block → Mini Block. End on Saved benchmarks.

## Search cheat sheet

V counts vertices and E counts undirected links. The graph occupies O(V+E). Space below is additional worst-case storage for these implementations.

| Search | Frontier and guarantee | Time | Space |
|---|---|---|---|
| BFS | FIFO, minimum hops | O(V+E) | O(V) |
| DFS | Stack, first route in traversal order, duplicate pending entries possible | O(V+E) | O(V+E) |
| UCS | Heap on cost g, minimum distance | O((V+E) log V) | O(V+E) |
| A* | Heap on g+h, minimum with our consistent heuristic | O((V+E) log V) | O(V+E) |
| Bidirectional Dijkstra | Two cost heaps, minimum on the positive undirected graph | O((V+E) log V) | O(V+E) |

## Likely questions

**Why can BFS lose?** In Q08 six links cost 164.088 m and seven cost 154.596 m. DFS follows adjacency order and optimizes neither measure.

**Why is A* admissible?** Every edge weight covers at least its endpoint displacement. By the triangle inequality, straight-line distance to the goal cannot exceed the remaining walk. Removing edges preserves the bound.

**Why continue after two searches meet?** The first meeting gives a candidate. Stop when the sum of valid frontier minima reaches the best complete cost or a frontier is exhausted.

**What does replanning remember?** Streamlit retains selections. NavigationAgent filters a fresh adjacency map and searches again. Reopening removes a closure from the request. SearchResult supplies the authoritative cost and ordered edge IDs.

**How do the maps agree?** Blender scripts build nine source envelopes plus illustrative facilities, surfaces and landscaping. The GLB includes textures. Python reverses samples when required and maps (east, north, up) to (east, up, minus north) around N01. Three.js caches the model and replaces overlays. Camera movement never changes graph distance. Use the 2D graph if WebGL fails.

**How reliable is the comparison?** Five warm-ups and 100 timed calls per combination. Report the mean of per-query medians. Separate tracemalloc calls measure Python allocations, excluding GPU memory. Three unreachable cases have no path cost. The stationary case is zero. Cost means cover 14 actual journeys. A* saved about 51% of UCS expansions here. Browser loading time is separate.

**How do I demonstrate stair avoidance?** Use A* from TUCK Shop to Cafe. Standard takes E29 (26.372 m). Avoid stairs excludes E29 and takes a 105.467 m detour. Strict step-free requires verified step-free connections.

**Who contributed what?** Daniyal built the backend (35% planned), Abdullah supplied mapping and data (15%), Zain built evaluation and 2D visualization (15%), and Abdul Moeed integrated the UI, 3D model and E63 (35%). Disclose ChatGPT and Codex assistance with planning, implementation, debugging, modelling and writing.
