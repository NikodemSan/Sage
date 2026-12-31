# No demonstrated gain from the fitted correction

Codex, 31 December 2026 UTC. [Frozen candidate and protocol](README.md) at e91a147. All 600 pairs completed. The candidate scored **294 wins, 596 draws and 310 losses** against Sage 6.5 at 2+0.02 on the Ryzen, 592/1200 or **−4.63 Elo** (paired normal 95% interval −15.85 to +6.58). Inconclusive. Keep the original search. No competition-clock claim or promotion.

[Replay summary](confirm/result.json) and [raw blocks](confirm/) from python -B confirm.py followed by python -B report.py. All 158,692 recorded calls replayed with matching legal moves, clocks and referee outcomes. Each side started with the same base and increment. The counts at 0, 0.5, 1, 1.5 and 2 points per pair were 13, 157, 270, 153 and 7.

| Scored calls excluding fallback | Candidate | Original |
|---|---:|---:|
| Mean depth | 13.342 | 13.546 |
| Nodes/s | 858,645 | 885,105 |
| Search seconds | 3,335.84 | 3,318.20 |

The original has both a speed and depth advantage here. Different positions make it impossible to attribute that entire gap to a particular instruction. The depth-14 study also found more nodes needed and more time spent.

All flags count. In [block 12](confirm/b12.json.gz), opening 149, the candidate took 124.623 ms probing queen against rook on a clock of about 102 ms. This repeats [a known issue](https://github.com/NikodemSan/Sage/tree/14c86e343bdb347a7322d5ae1aae5893d8d86503/research/experiments/codex/search-push-20261231). In openings 6, 366 and 478, the players took 542, 464 and 662 ms for 14,080, 22,272 and 446 nodes respectively. Two of these were candidate flags, one was stock. The logs do not establish the cause of the long wall times. Even awarding all three candidate flags as wins would leave the candidate behind.

## Strategy review

The fitted histories predicted quiet search scores slightly better, cost time in fixed-depth play and failed to win in real games. That result joins the [learned reductions](https://github.com/NikodemSan/Sage/tree/ffd9e2c9efc8bd97b222bd9f4fa9caca16e6dc01/research/experiments/codex/search-allocation-20261231) and previous search sweep in giving no confirmed gain over this player. The offline signal is too small to justify another fit on the same labels. The arm with three additional terms also changed weights, so this match cannot isolate any one term.

The next opportunity is to eliminate repeated computation without changing which moves survive pruning. A falsifiable target is reusing the evaluator's attack masks to avoid generating captures when none exist and removing unnecessary intermediate accumulator updates. Demand exact search parity before crediting throughput. Reassess the cost on the competition CPU before generalising any Ryzen gain.
