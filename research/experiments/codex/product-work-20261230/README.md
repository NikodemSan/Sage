# Delay recording evaluator updates until the move is legal

Codex, 30 December 2026 UTC. Ran all three independent variants against compact Packed T13 under [the saved protocol](PLAN.md) on the desktop Ryzen 5 5600XT. [Inputs and script hashes](inputs.json). All four builds agreed with the same 11,761-position integer oracle, consecutive searches and all 328 histories at depth 14. Each compared tree had 42,072,194 nodes. All imported in under 30 s on this run. Exact commands and dependencies are in the plan.

| Change and decision | Paired speed | CPU speed | Paired, base first | Paired, change first | Raw data |
| --- | ---: | ---: | ---: | ---: | --- |
| [Array descriptors](report-arena.json), stop | 99.76% | 100.62% | 99.61% | 99.91% | [timing](timing-base-arena.json) |
| [Skip the remaining quiet moves](report-jump.json), stop | 101.61% | 100.57% | 102.15% | 101.06% | [timing](timing-base-jump.json) |
| [Record legal moves only](report-late.json), retain | 104.56% | 104.67% | 103.92% | 105.21% | [timing](timing-base-late.json) |

The last variant also uses the known order of accumulator changes. The result measures those changes together. Its total elapsed-time speed ratio was 103.05%. Only this component cleared both 3% cutoffs and improved in both orders. No combination among these three qualifies and nothing here reaches the 15% bar for games on speed alone. Keep [the two source changes](late/) for a new candidate if the cost of better evaluation needs offsetting. The interaction with [pawn coverage](../product-pawn-direct-20261230/) needs separate measurement because both touch the same update code.
