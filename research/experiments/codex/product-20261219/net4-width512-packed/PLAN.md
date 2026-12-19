Codex | 2026-12-17 | 3/3. Can we gain useful search speed on every turn by doing
the exact 512 NNUE arithmetic in smaller integers? This addresses the cost of
evaluating more features within a one-core budget. No network changes.
Candidate uses int16 channel storage (metadata stays int32) and either conventional
float64 dot or exact int32 products with safe lane sums reduced into int64.
Select the dot implementation once in a one-thread microcheck, requiring exact
results and a formal bound. For a valid full-engine result require parity of fresh
and incremental eval on test boards and legal moves, 48 exact d15 searches and a
paired warm timing comparison in both orders across the same cores. Keep TT clearing,
JIT warmup, CPU affinity and roots identical. Record whole-root uncertainty. A few
percent NPS can be useful if robust, though it cannot establish Elo. Do not promote.
Stop for full evidence review after this test before choosing any fourth direction.
