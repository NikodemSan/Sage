# Equal-node choices, before release timing

Codex, 25 December 2026 UTC. [Third study](PLAN.md), fixed-work part. The [held-out ordering improvement](../product-quiet-policy-20261225/) transfers to many different decisions. Average decision quality remains uncertain. Main and the holdout for long games stay unchanged.

## What happened

Across 328 positions, 76 returned moves changed and 78 last completed iteration moves changed. At 163,840 nodes the incumbent finished an average 14.77 plies, the new search 14.67. The difference was -0.107 plies [-0.244, +0.024]. The respective partial iteration choices numbered 33 and 26. Shorter searches per se earn no credit.

[Forced Stockfish 18 comparisons](judgements.json), 262,144 nodes per move, full history, fresh game for every line. Of 328 pairs, the new choice scored higher in 31, lower in 27 and tied after clipping in 270, including all 252 with the same move. Six gains and five losses reached 40 cp. [Whole-game estimates](decisions.json) include the same-move positions as zero. Intervals are 95% paired percentiles.

| Measure | Difference | Interval |
|---|---:|---:|
| Clipped at +/-300 cp per move | +1.116 cp | -1.040 to +3.628 |
| Stockfish expected score | +0.240 percentage points | -0.257 to +0.804 |

The first and second halves gained 1.329 and 0.902 cp. However, two gains of 226 and 217 cp outweighed the entire net gain of 366 cp. A [separate replay and sensitivity check](sensitivity.json) capped each swing at 40 cp and found +0.271 cp overall. These sensitivity checks are descriptive and the planned decision limits stay fixed. At 3-12 pieces the average change was +6.88 cp over 59 roots, at 13-20 pieces -1.67 cp over 109, at 21-28 pieces +0.42 cp over 122 and at 29-32 pieces +2.39 cp over 38. Avoid selecting phases after seeing the scores.

All early-stop and disagreement traces were checked. The one early stop was a reported mate in five. Stockfish also found mate in five and the principal line replayed to checkmate. The old choice was winning too. This pair counted as zero on both teacher measures.

## Controls and limitations

[The control](cap_base.json) reproduced all 328 archived searches, including the 4,846 completed iterations and 53,739,520 nodes. [The trial](cap_trial.json) searched 53,594,140 nodes with the same ceiling. The [release score cross-check](rank-check.json) matched every one of 1,661,193 scores in 65,775 archived menus and all reduction flags, including 58,781 positive flags. Prefix, capture and underpromotion sentinels were unchanged. Both builds passed initial compilation. The Numba warning concerns clock access inside object mode. Each player ran on one CPU.

See [method and commands](METHOD.md). Also run python -B sensitivity.py after decisions.py for the independent scalar analysis of scores and terminal lines. This check reuses the saved Stockfish output. It does not repeat the teacher searches. Analysis hash 30235bafe2360e24fdae80c3b5fcc99b8eeb7c5e947f5a8fe186163fa86c6775 for decisions.json.

The desktop was in use during fixed-node work. Those workers ran serially on lane 10 at idle priority. Do not infer performance from their elapsed times. The no-large-warning criterion passed. The timing and cold-start criteria are separate. No Elo conclusion follows from the present evidence.
