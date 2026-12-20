# Algorithm comparison - Air University E-9 | Draft walking simulation

> **Draft data.** Walking links and lengths are unverified candidates pending the field survey; stairs/accessibility are placeholders. Report these as simulation results.

| Algorithm | Found | Shortest | Mean cost ratio | Max cost ratio | Mean expanded | Mean time (µs) | Mean peak memory (KiB) |
|---|---|---|---|---|---|---|---|
| BFS | 15/18 | 11 | 1.0578 | 1.4713 | 21.06 | 4.5 | 2.184 |
| DFS | 15/18 | 4 | 4.7014 | 26.8519 | 22.17 | 6.4 | 1.514 |
| UCS | 15/18 | 15 | 1.0 | 1.0 | 20.56 | 9.4 | 2.133 |
| A* | 15/18 | 15 | 1.0 | 1.0 | 10.11 | 7.0 | 1.604 |
| Bidirectional | 15/18 | 15 | 1.0 | 1.0 | 13.89 | 12.6 | 3.036 |

Cost ratio = route cost / independent NetworkX shortest cost (1.0 = shortest). Time = mean over queries of the per-query median search time. Memory = tracemalloc peak Python allocations during search.
