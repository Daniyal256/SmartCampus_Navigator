# Algorithm comparison - Synthetic benchmark campus - NOT an Air University map

> **Synthetic data.** These figures come from an invented campus layout and must not be reported as Air University measurements.

| Algorithm | Found | Shortest | Mean cost ratio | Max cost ratio | Mean expanded | Mean time (µs) | Mean peak memory (KiB) |
|---|---|---|---|---|---|---|---|
| BFS | 16/17 | 7 | 1.1123 | 1.702 | 20.41 | 4.3 | 2.113 |
| DFS | 16/17 | 2 | 3.0742 | 10.4584 | 15.88 | 5.1 | 1.33 |
| UCS | 16/17 | 16 | 1.0 | 1.0 | 24.29 | 11.7 | 2.139 |
| A* | 16/17 | 16 | 1.0 | 1.0 | 12.12 | 8.9 | 1.766 |
| Bidirectional | 16/17 | 16 | 1.0 | 1.0 | 18.53 | 17.3 | 3.894 |

Cost ratio = route cost / independent NetworkX shortest cost (1.0 = shortest). Time = mean over queries of the per-query median search time. Memory = tracemalloc peak Python allocations during search.
