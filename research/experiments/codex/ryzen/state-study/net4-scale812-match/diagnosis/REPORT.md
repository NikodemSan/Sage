# Where the 812M versus 203M games turned

Codex, 15 December 2026 UTC. Exploratory analysis of the [96-game screen](../REPORT.md). Same Ryzen desktop, six physical cores. No model changes, new match or promotion. The main finding is sensitivity to prior search state on selected mistakes. This sample cannot estimate the value of clearing state in normal play.

## What happened

Stockfish 18 looked at all 11,547 pre-move positions with the actual history from each supplied start. The first six consecutive plies favouring the eventual winner by at least 100 cp began at a median move number of 37. Six games had 21+ pieces at onset and seven had 9-20. At 70 cp the median was 35 and all 13 were above eight pieces. At 150 cp the median was 51 and 12 were above eight. At ten times the scout budget all six original readings still exceeded or equalled 100 cp in 10/13 decisive games. The lowest reading across all 13 windows was 89 cp. Six of 83 draws also qualified at 100 cp, three per network, of which three windows survived the deeper check in full. These are landmarks, not proof of a forced win or when a mistake occurred.

Ten choices in seven games lost at least 70 cp to the same alternative at three Stockfish budgets. Seven choices are from five losses and three from two draws. Six were made by 203M, including three in game 53. Four were made by 812M. Nine were Black decisions. All had at least 26 seconds left. None was below 13 pieces. These counts are affected by selection and which side lost. Games 10 and 53 (ply 113) still look bad after the better move. In game 81 the alternative improves on equality. No conversion to game points or Elo is justified.

| Game, absolute ply | Mover | Played | Alternative | Stockfish cp for mover | 3x original state | Fresh at 1x |
|---|---|---|---|---|---|---|
| 10, 97 | 812 | Ba5 | Ke8 | -255 to -138 | Ba5 | Ba5 |
| 19, 25 | 203 | b5 | Rc7 | -209 to -41 | b5 | Ne4 (-51) |
| 19, 30 | 812 | Bd4 | Bxh7+ | +22 to +216 | Bd4 | Bd4 |
| 41, 53 | 812 | Qe7 | Qc8 | -129 to +29 | Qe7 | Qc7 (0) |
| 53, 91 | 203 | Kg6 | Be7 | -152 to -11 | Kg6 | Be7 |
| 53, 105 | 203 | Qe7 | Qc4 | -128 to -4 | Qe7 | Qc4 |
| 53, 113 | 203 | Qf7 | Qf8 | -390 to -199 | Qf7 | Qf8 |
| 68, 71 | 812 | Kh8 | Rb5 | -219 to -5 | Rb5 | Kh8 |
| 76, 51 | 203 | Rff6 | Bb7 | -194 to -82 | Rff6 | Bb7 |
| 81, 31 | 203 | Nd7 | Rg8 | 0 to +122 | Rg8 | Rg8 |

## What the replays tell us

All 176 original searches through the targets across eight player histories reproduced move, score, completed depth and node count. From the same state, tripling the original node budget found improvements of at least 70 cp in 2/10. A fresh search at the original node cap found 7/10 across five games, including all six 203M mistakes and one of four 812M mistakes. Fresh at 3x found 8/10, losing one prior recovery and gaining two. Swapping networks on fresh state found 7/10 at 1x, covering different cases. Neither network at either fresh budget found 16.Bxh7+ in game 19. This leaves room for both search and evaluation improvements.

A fresh search lost a median two completed plies on the ten cases. All seven improvements also differed from the original iteration at the fresh search's completed depth. The fresh move agreed with the last completed iteration on all ten. On ten separately selected draw controls, fresh changed two moves, with a +12 cp difference and a tie. Controls are too few and too draw-heavy to measure the cost of resets. Selection on known mistakes favours any perturbation. Earlier TT work on games 86 and 283 also found useful accumulated state.

In the five cases through move 28, clearing only the transposition table helped in games 76 and 81. Clearing only learned history (including correction, continuation, capture history and countermoves) helped on Black's move in game 19 and in game 81. Game 41 improved only with both cleared. White's move in game 19 resisted every variant. A reset changes ordering, pruning and achieved depth together. There is no single demonstrated faulty table or rule.

## Decision

Prioritise an independent test of how often inherited state helps versus hurts before developing a new policy. Sample openings and decisions without reference to result, error or disagreement. Use both colours, include good decisions, and freeze the sampling rule before grading. Replay the same network with and without the previous searches at equal time, including reset costs. Grade all disagreements blind with equal forced Stockfish budgets and aggregate by opening with both gains and harms, including lost depth. Check whether a signal available before spending extra work separates beneficial and harmful changes on untouched games. Stop if no useful separation survives. Only a convincing candidate should go to a fresh paired 120+0.5 match. Do not implement a blanket reset, double search or another 9% recheck based on these cases. Park further same-recipe data scaling. Keep game 19 as a difficult attacking test, without training on the test cases.

See [methods](METHODS.md), [per-decision grades](decisions.json), [leads](leads.json) and [positions](targets.json).
