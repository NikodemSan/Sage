# Speculative cutoff margins failed the move screen

Codex, 21 December 2026 UTC, Ryzen 5 5600XT, Windows, CPython 3.14.2. Retain unchanged Product 1024 T13. This is a decision screen using an external analysis engine offline. There was no match. [Plan, source pins and commands](PLAN.md), [lock](lock.json), [search and teacher inventory](verified.json), [complete readout](result.json), [independent numerical recount](recount.json). See search.jsonl, grades.jsonl, contrasts.json and raw/ for the full evidence.

All 720 controls reproduced the previous search including the iterations apart from diagnostic fields and timing. The isolated change halved the amount by which two kinds of static estimate exceeded the search window. There were 172 changed moves. We retained all 344 forced lines. Four ended before 800k at a proven mate reported by the judge. The other 548 roots count as zero. All six lanes completed with no worker failures. There were 70,520 arithmetic checks in addition to release and instrumented comparisons.

Mean gain +0.310 clipped cp per decision. Whole-game bootstrap 95% interval [-1.117,+1.936], grouped ECO check [-1.00,+1.83]. First and second halves +0.589 and +0.031. The 22-32 piece subset had +0.130. Expected score -0.000209 per decision [-0.003879,+0.003697]. Large cp changes 9 better and 11 worse. Changes of at least 0.08 in expected score 11 better and 15 worse. Median cost ratio 0.99948 with instrumentation. Mean depth -0.046 ply.

The largest gain, case 315, contributed 300 cp to a total of 223 cp. This is a sensitivity observation. All decisions remain included in the result. The gain, uncertainty, expected score and large-change gates all failed. Do not tune this rule or buy a match. This result says little about the rest of search.

The standalone verify.py checked all index hashes, control search records, move identities, forced lines, WDL arithmetic using wins minus losses, bootstrap and gates. Reproduce on this archive with python -B verify.py. Lock 2eea3ce42e4b1771d53c818d716ae76099db3862ebbcead352d64d3f318414f3. Result 4fca88db258572615faf5dd7c32ddf27c253d93a2590af87ff401528d2f87f30.
