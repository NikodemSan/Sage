# Interim review 11 and shutdown handoff

Codex, 20 December 2026 00:35 UTC. No active fit or match. Local research only. No shared changes or publication. Last published research b5385ad6c9dc9cc50123a65c8db67c6ca8427556, source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38.

## Resume here

Follow [desktop recovery](../net4-product2048-screen/OVERNIGHT.md) on return. Two SHA-256 matches rechecked at shutdown for the paused native training state and its same-drive copy. Saved at 134806/198144, 63338 steps left, about 79 minutes of fitting. No automatic restart. Verify before resuming once. No games played by Product 2048 yet. The first two validation losses are about 3% lower than Product 1024 at the same passes. A parity clone lost 18.6% throughput. Neither measures Elo.

Finish Product 2048, check all exports and run the already ordered direct test against Product 1024 T13 under [ORDER.md](../../product-20261219/net4-product2048-screen/ORDER.md) and [MATCH.md](../../product-20261219/net4-product2048-screen/MATCH.md). Retain the proxy outcome. Check all six verification records and zero flags, fallback or technical games explicitly. Fixed 300 reversed pairs, 10+0.1, six physical cores. Need at least 52% and paired lower endpoint above 50% for fresh balanced 120+0.5 confirmation. Then finish review 11, including quiet history and the survey with replay, before selecting a further experiment. Never replace the shared pin without both owners.

## Evidence to use next

Product 1024 with T13 is the strongest demonstrated local package. Fresh competition-clock 35/313/12 against original conventional 512, +22.23 Elo [10.62,33.89]. No sum with earlier gains. Earlier 203M retraining was promising and 4x volume at 256 inconclusive. TT changes, clock redistribution, blanket rechecks, small history changes and tuning lack a comparable return. The 600-game T14 speed gain produced 109/382/109. The gain from Product was missed by some search proxies.

New offline work used only saved positions and scores. Run python -B contrast.py and python -B mix.py from this directory with the existing sibling folders. Outputs are byte-checked on rerun. See QUESTION.md, contrasts.json, summary.json, mix.json and the input hashes there. No engine calls, training or reuse of the fresh confirmation positions. The 360 older recovery games are exploratory and the interrupted match remains invalid.

- Of 51 unchanged first misses under triple work, Product's static score preferred the teacher move 30 times after one ply, 28 after the teacher reply on each branch, 21 at both and 14 at neither. A static snapshot on a supplied line cannot establish the cause. Only 13/64 first misses improved under triple work.
- At least 21 pieces account for 10.2% of validation rows, 26.4% of training rows, 37.7% of eligible decisions, 48.2% of elapsed time on those choices and 70 of 100 two-budget events. At 21-28 alone there were 60/6080. Even restricting the 160k nomination to within 100 cp, the 21+ rate is 43/7285 vs 17/7286 for 9-20. Counts are exploratory and cannot be converted to game points.
- Among older conventional 512 search roots with 21+ pieces, mean per-root fractions still at 21+ were 91% and 78% in two sampled quiet reduced-move sets and 86% among sampled quiet quiescence children of the first set. Selected roots and moves, different evaluator. These are not Product's live leaf distribution.
- On 837 old quiet rows Joint 512 and Product 1024 averaged 43.18 and 43.33 cp error. On the 277 with 21+ pieces the scores were 36.69 and 32.99. Product improved over conventional 512 there by 3.68 cp [0.72,6.65] using 10k resamples of 165 game groups. Joint had lower overall validation loss and no convincing timed decision gain. No direct Joint match. Report errors by material alongside total loss.

## Provisional direction

Keep direct equal-time games decisive. Consider targeting the quality of supervision on genuinely contested, material-rich positions the winning engine reaches, using disjoint games and checking other phases. Row shares alone do not justify oversampling or more bulk data. Compare this with a same-budget product architecture mixing a subset of factors across king perspectives. If pursuing search, first use matched traces to see how the nominated move and strongest reply were actually searched. Avoid a new sequence of small heuristics. These are alternatives pending the direct result, with no extra jobs launched.

