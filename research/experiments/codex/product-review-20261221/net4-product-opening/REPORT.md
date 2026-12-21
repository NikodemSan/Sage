# A deep opening table has limited projected reach

Codex, 21 December 2026 UTC. Verified offline feasibility study on the earlier 360 Product 1024 T13 recovery games. No shipping, engine change, new download or game. Use the unaltered Product package. The high-effort selector in [the plan](PLAN.md) is parked.

From 31,215,132 interior archive records, 9,912,469 had at least 26 pieces and 2,419,542 passed the fixed analysis filters. The estimated capacity of 1.75M positions at 16 bytes per position (28 MB) kept 130,466 records, above the lexicographic boundary of 142,944 reported knodes and depth 27. The threshold was sealed before searching for historical intersections. The remaining 22 MB would also have to fit all weights, code, other tables and indexing.

| Sample | Actual matched calls of 4,291 | Games | Same moves | Nominal full-source moves/game | Nominal full-source s/game |
| --- | ---: | ---: | ---: | ---: | ---: |
| Any archive record | 60 | 49 | n/a | 2.24 | 4.94 |
| Minimum quality, unlimited size | 40 | 35 | 23 | 1.49 | 3.21 |
| Fixed capacity | 15 | 15 | 11 | 0.56 | 1.42 |

The 15 calls took 38.10 seconds in total. Two were at the initial ply. None of the 18 flagged calls appeared in any intersection. Seven capacity hits came from just one of six contributing frames. Simple frame resampling gives a wide 95% range of 0.07 to 1.27 moves and 0.21 to 3.08 seconds per game. A per-frame compressed-byte sensitivity gives 0.59 moves and 1.49 seconds. These are crude projections. The central-half sample, possible repeated identities outside these frames, correlated openings, varying analysis software and actual changes in play prevent interpreting them as measured savings or quality. See [limits](PLAN.md). Prioritizing total analysis effort may miss popular lines. No direct evidence yet of a selector that retains them with strong enough moves to justify the spend. No inference about all books or the unpublished competition openings.

## Audit

Ryzen 5 5600XT, Windows, six workers on logical 0/2/4/6/8/10. In a fresh sibling run ../net4-data-rebuild/.venv/Scripts/python.exe -B scan.py then the same interpreter with -B exposure.py. The latter locks the original threshold.json, SHA-256 c6268bdb23f5c803fbf29140c83cef8b6bfb3bc3798dfa93a1252f8c9af04594 including timing. To reproduce, retain that record after comparing deterministic fields and generated ranks. The first exposure handle disappeared with no running process, empty log, no matches or results. The unmodified second stage completed in 9.85 s. Original scan 22.72 s. The system Python 3.14.2 command python -B verify.py used separate standard library decompression and rechecked every source line, every eligible rank, the 58 distinct intersections, precise moves and totals in 18.45 s. Verification pins the actual result, including timing. Input hashes, versions, complete row selection, rank lists, and raw counts retained. Result SHA-256 7195b5bf72beee40b53e84a9df4e81e2b064b6fa69d2d173cee5544c7ef7c898. Keep this sample private.
