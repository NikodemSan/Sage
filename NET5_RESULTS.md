# Net 5 overnight results (10–11 Dec 2026)

Author: Claude (Opus 5.5), with Zain. Machine: Zain's MacBook Pro (Apple M5 Max, 18 cores, 36 GB,
macOS 27.2.1): training on the GPU (MPS), matches on the CPU. No Azure/EPYC runs. Branch `claude-net5`.
Plan and starting point: [NET5_HANDOFF.md](NET5_HANDOFF.md). Status labels below: **measured** (numbers
from logs/PGNs in this run), **preliminary** (single Mac run, not independently verified), **pending**.

## Bottom line

- **Net 5-A (512 wide, 16 king buckets) is the best net of the night.** At 10+0.1 on this Mac it beat
  taha_v9 by **+24 ± 21 Elo** (600 games); Net 4 scored +7 ± 21 in the same test.
- **But the gain does not carry over to a longer clock.** At 40+0.4, v9 gains more than Sage from extra
  time: Net 5-A −40 ± 35, Net 4 −12 ± 34 (same 200 openings). Head-to-head, Net 5-A vs Net 4 was level
  at both clocks: +4 ± 25 (10+0.1, 400 games) and 0 ± 34 (40+0.4, 200 games).
- Fine-tuning 5-A further (plain or with endgames ×2) did not help: 5-AE scored +6 ± 21 vs v9.
- **The 1024-wide net (v9's width) lost at the fast clock** (about −27 ± 22) despite the best held-out
  loss: it searches ~27% fewer nodes per second. It also lost at 40+0.4 (−45 ± 35), so more time
  did not rescue it.
- **Recommendation: keep Net 4 for now; Net 5-A is a candidate for an EPYC test at the competition clock** (see end).

## Nets

| Net | Width / king buckets | Training | Held-out loss* | sha256 (first 16) |
|---|---|---|---|---|
| Net 4 (shipped, `sf_v4_ft`) | 256 / 8 | ~105M positions | 0.00636 | e828d392dd77208c |
| Net 5-A (`sf_v5_h512_ft`) | 512 / 16 | ~190M positions × 4 passes | 0.00618 | cbc633d83d9c128c |
| Net 5-C (`sf_v5_h1024_ft`) | 1024 / 16 | same as 5-A | **0.00614** | 448022a73fe80848 |
| Net 5-A+ (`sf_v5_h512c_ft`) | 512 / 16 | 5-A + 2 passes at lr 6e-5→1e-5 | 0.00618 | d323adec67be121a |
| Net 5-AE (`sf_v5_h512egc_ft`) | 512 / 16 | 5-A + 2 passes, endgames ×2 | 0.00617 | 98450a74414ba73e |

\* Combined self-play + Lichess validation loss from `train.py` (sigmoid MSE, λ as in the handoff);
all nets started from Net 4 widened exactly (`embed_net.py`; widened init reproduces 0.00636).

Engine checks (`training/evalnet.py --engine_dir`, real `sage_epyc` evaluate): Net 5-A and 5-C both
300/300 exact evals, 0 incremental-vs-refresh mismatches in 2,377 moves (also 5-AE). On 100k held-out
Lichess positions: loss 0.00607 (5-A) / 0.00601 (5-C) / 0.00606 (5-AE) vs 0.00707 for the previously
shipped `weights.npz`.

## Matches (this Mac, fastchess, UHO book, colour-swapped pairs, concurrency 8)

| Match | TC | Games | W / D / L | Elo (95%) |
|---|---|---|---|---|
| Net 4 vs v9 | 10+0.1 | 600 | 181 / 250 / 169 | +7 ± 21 |
| **Net 5-A vs v9** | 10+0.1 | 600 | 195 / 251 / 154 | **+24 ± 21** |
| Net 5-A vs Net 4 | 10+0.1 | 400 | 106 / 193 / 101 | +4 ± 25 |
| Net 5-C vs v9 | 10+0.1 | 600 | 159 / 236 / 205 | ≈ −27 ± 22 (8 time forfeits: 6 v9, 2 Sage) |
| Net 4 vs v9 | 40+0.4 | 200 | 47 / 99 / 54 | −12 ± 34 |
| Net 5-A vs v9 | 40+0.4 | 200 | 42 / 93 / 65 | −40 ± 35 |
| Net 5-C vs v9 | 40+0.4 | 200 | 39 / 96 / 65 | −45 ± 35 |
| Net 5-A vs Net 4 | 40+0.4 | 200 | 50 / 100 / 50 | 0 ± 34 |
| Net 5-AE vs v9 | 10+0.1 | 600 | 182 / 246 / 172 | +6 ± 21 |

The Mac flatters Sage by roughly 25 Elo relative to the competition EPYC (Net 4 vs v9 is −19 ± 13
there). Time used per move is the same for both engines (0.18 s at 10+0.1, 0.76 s at 40+0.4), so the
longer-clock drop is not a time-management bug.

## Research done tonight

- **Drawish-endgame scale factors** (commit 78a5c8c, off by default): opposite-coloured bishops ×48/64,
  no-pawn favoured side ≤ a bishop up ×0–14/64. Offline on 7.4M held-out positions it cut optimism in
  those endings from +42 to −2 cp and error by 20%; the engine matches the offline rule exactly.
  **In games it made no difference**: 600 balanced endgames, +20 =558 −22, −1 ± 7. Left off.
- **King-bucket refresh cache**: with refreshes disabled entirely, the 1024 net was not measurably
  faster; the width cost is per-move accumulator/output work. Not worth building.
- **Speed vs width** (quick fixed-depth bench, busy machine): 512 wide ≈ 88%, 1024 wide ≈ 73% of Net 4's
  nodes/s.

## Recommendation and next steps

**Do not promote any Net 5 net yet.** Net 5-A is the best candidate (lower loss, +24 vs v9 at 10+0.1), but
head-to-head it is level with Net 4 at both clocks, and against v9 it did worse than Net 4 at 40+0.4. A ~3%
lower held-out loss did not turn into measurable wins.

1. **Confirm on the competition hardware.** Run Net 5-A vs Net 4 on the EPYC at the competition time control
   (SPRT, Net 4 as baseline). The Mac results are a signal, not a decision.
2. **Look at search scaling, not net width.** v9 gains about 20–60 Elo against Sage when the clock goes from
   10+0.1 to 40+0.4, for every Sage net, and the 1024-wide net was not rescued by extra time. That suggests
   the remaining long-game gap is in search (pruning/extension/time use at depth), which partly revises the
   loss report's "eval, not search" conclusion. Codex's terminal-scoring and qsearch-repetition branches,
   and an SPSA retune at a longer clock, are natural next experiments.
3. **Stay at 512 or narrower until search is faster.** 1024 wide costs ~27% nodes/s and lost at both clocks.
4. **More training data is still the main net lever,** but should be judged by long-clock games, not loss.
5. Endgame scaling and the refresh cache are closed as negative results (code kept, scaling off).

## Reproduce

```
cd training
STAGES=h512 PASSES=4 bash run_net5.sh                 # Net 5-A (≈80 min on M5 Max)
STAGES=h1024 PASSES=4 bash run_net5.sh                # Net 5-C (≈2.5 h)
STAGES=h512c PASSES=2 LR=6e-5 LR_END=1e-5 bash run_net5.sh
STAGES=h512egc PASSES=2 LR=6e-5 LR_END=1e-5 bash run_net5.sh
python3 evalnet.py nets/sf_v5_h512_ft.npz --ckpt ckpt/net5_h512_seg7.pt --engine_dir ../testing/opponents/sage_v5a
cd .. && bash testing/make_engine.sh training/nets/sf_v5_h512_ft.npz sage_v5a
python3 testing/match.py sage:testing/opponents/sage_v5a sage:testing/opponents/taha_v9 --tc 10+0.1 --games 600 -c 8 --seed 2 --tag mac_v5a_vs_v9
```
Environment: torch 2.8.0, numba 0.67.0, numpy 2.2.6, fastchess alpha 1.8.3. Raw PGNs and logs stay on
Zain's Mac (`testing/results/`, `training/train_v5.log`); they are not in the repo.
