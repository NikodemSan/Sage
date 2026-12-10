# claude-refined: what changed and how strong it is

Work on branch `claude-refined`, 10 Dec 2026. The original engine at the repo root is untouched.
Everything follows the AI Chessathon rules: Python 3.12 + numba only, one core, 2 GB RAM,
30 s init, 120 s + 0.5 s clock, 50 MB zip, networks trained by us.

## Folders

| Folder | What it is |
|---|---|
| `sage_epyc/` | **Current best engine.** Rewritten search + speed fixes for the AMD EPYC 9V74 + net `sf_v4_ft` ("Net 4"). |
| `sage_refined/` | Earlier step: rewritten search + net `sf_v2_ft` ("Net 2"). |
| `training/` | Data generation (Stockfish self-play, Lichess eval DB conversion), PyTorch trainer with QAT, bit-exact export. |
| `training/nets/` | Trained networks (same `weights.npz` format the engine loads). |
| `testing/` | fastchess match runner, SPRT, Stockfish gauntlet, UCI wrapper for the Python engine, SPSA tuner. |

## Results vs the 2nd-place engine (taha_v9 / London v9)

Measured on an Azure VM with the competition CPU (AMD EPYC 9V74), 10 s + 0.1 s, 400 games each,
UHO opening book, colour-swapped pairs, no time forfeits.

| Sage version | Elo vs v9 (95%) | W / D / L |
|---|---|---|
| New search + Net 2 | −140 ± 27 | 66 / 115 / 219 |
| New search + Net 3 | −96 ± 25 | 73 / 146 / 181 |
| New search + Net 3 Wide (512) | −72 ± 23 | 88 / 142 / 170 |
| New search + Net 4 | −52 ± 22 | 86 / 169 / 145 |
| New search + Net 4 Wide (512) | −83 ± 24 | 85 / 136 / 179 |
| **EPYC-fast engine + Net 4 (`sage_epyc/`)** | **−12 ± 27** | **115 / 156 / 129** |

Other milestones: search rewrite vs original +168 ± 39 (Mac); Net 2 vs original net +110 ± 52;
Net 3 vs Net 2 +74 ± 27; Net 4 vs Net 3 Wide +51 ± 17 (600 games); fast engine vs same engine
unoptimised +31 ± 24. Original Sage ≈ 2840 on Stockfish's UCI_Elo scale (Mac, 10 s + 0.1 s).

## Networks

All 6144 → 256 (or 512) ×2 → 8 output buckets, residual over the material/PST baseline,
fine-tuned from the team's own original Sage weights on Stockfish self-play positions plus the
CC0 Lichess evaluation database (~195M positions converted). No published network was used.

## Speed fixes in `sage_epyc/` (eval and search unchanged, identical node counts)

1. numba array refcounts use atomic instructions that are slow on Zen 4: patched at import time
   from our own source (`zboard.py`) to plain increments (single-threaded engine). Works on a stock,
   read-only numba 0.67; falls back to stock behaviour on error; `SAGE_ATOMIC_REFCOUNT=1` disables it.
2. NNUE output dot product was scalar because `inline='always'` dropped fastmath: now vectorised.
3. Transposition table packed into one array, one cache line per probe.

Init time with a cold numba cache on the EPYC: ~15 s (limit 30 s).

## Next

SPSA tuning of the search constants on the EPYC; analysis of lost games; more training data.
