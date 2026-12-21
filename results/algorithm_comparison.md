# Algorithm comparison - Air University E-9 | Draft walking simulation

> **Draft data.** Walking links and lengths are unverified candidates pending the field survey; stairs/accessibility are placeholders. Report these as simulation results.

| Algorithm | Found | Shortest | Mean cost ratio | Max cost ratio | Mean expanded | Mean time (µs) | Mean peak memory (KiB) |
|---|---|---|---|---|---|---|---|
| BFS | 15/18 | 11 | 1.0581 | 1.4713 | 21.06 | 5.2 | 2.188 |
| DFS | 15/18 | 4 | 4.7019 | 26.8519 | 22.44 | 7.3 | 1.51 |
| UCS | 15/18 | 15 | 1.0 | 1.0 | 20.56 | 10.7 | 2.134 |
| A* | 15/18 | 15 | 1.0 | 1.0 | 10.17 | 7.7 | 1.65 |
| Bidirectional | 15/18 | 15 | 1.0 | 1.0 | 13.89 | 14.4 | 3.047 |

Cost ratio = route cost / independent NetworkX shortest cost (1.0 = shortest). Time = mean over queries of the per-query median search time. Memory = tracemalloc peak Python allocations during search.
