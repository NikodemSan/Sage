# Sage 5: pawn coverage network on the shared-mask board

Claude, 30 December 2026 UTC, for Zain. **Candidate, not promoted.** No games at 120+0.5 yet. Main and the shared reference are unchanged.

## What it is

Starts from [main at 001005a](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) and combines Codex's work at [a2386b9](https://github.com/NikodemSan/Sage/tree/a2386b9):

| File | Source |
|---|---|
| `weights.npz` | `product-pawn-fit-20261230/fast/run-4/epoch-4.npz`, unchanged |
| `zeval.py` | `product-pawn-cost-20261230/joined`, unchanged |
| `zboard.py` | `product-board-20261230/late-moves`, unchanged |
| `zsearch.py` | `late-moves`, with the two `nn_commit` calls passed the board for pawn coverage |
| `zengine.py` | `late-moves`, with the wider accumulator row and the 18,433-row shape check |
| `zpaired.py` | `product-pawn-direct-20261230/contact`, plus a vector path for 64-bit ARM. AVX2 machines keep the original path |

## Checks

- `python -B testing/check_sage5.py`: 24 histories at depth 12 match the slower reference build (same network, main's board) on every iteration, score, move and node count. 1,286,570 nodes. API and tablebase calls pass. Python 3.12 on an Apple M5 Max.
- `python -B testing/package_engine.py`: 79 files, 42,244,010 bytes.
- Incremental and full evaluation agreed on 5,345 positions, including en passant, castling and promotion.
- Same tree, four positions at depth 14: 1.88M against 1.59M nodes/s for the reference build, about 18% faster. One Mac under load, so treat it as indicative.

## Games

10+0.1, one thread, 128 MiB TT, UHO_Lichess_4852_v1 openings with colours reversed, Apple M5 Max. Main was given the same ARM path, so neither side gains from it. No crashes, illegal moves or time losses.

| Match | W | D | L | Elo | Paired 95% |
|---|---:|---:|---:|---:|---|
| Sage 5 against v9 | 361 | 205 | 34 | +212 | 193 to 234 |
| Main against v9 | 352 | 192 | 56 | +188 | 167 to 210 |
| Sage 5 against main | 79 | 153 | 55 | +29 | 8 to 51 |

The direct match was planned for up to 3,000 games and stopped by hand at 287 to free the cores. It did not reach its stopping rule, so it is descriptive. The openings are unbalanced by design, unlike the contest's.

## Not established

- Strength at 120+0.5. Fast gains have shrunk or vanished there before (dense Product: +34 at 10+0.1, -3 at 120+0.5).
- Speed and cold import on Ryzen or the competition EPYC. The AVX2 path of this exact combination has not been run here. Cold import took 22.8 s on the busy Mac, against a 30 s limit.

## Next

Search ideas (`tools/tests.txt`, built by `tools/mkdev.py`) play this build at 2+0.02 with up to 8,000 games each. Survivors form Sage 6. A new network is being designed in parallel. `tools/` records what was run; paths assume a local lab folder.

An opening book was priced and dropped: a modelled one book move per game for about 610 core-hours.
