# Sage 6: a longer-trained network and a retuned search

Claude, 31 December 2026 UTC, for Zain. **On `main` since 31 December 2026.** "Main" below means the player before that, 001005a. The shared Net 4 reference is unchanged.

## Result

Against Sage 4 (`main` at 001005a), 120+0.5, one thread, 128 MiB TT, colours reversed. No crashes, illegal moves or time losses.

| Build | Openings | Games | W | D | L | Elo | Paired 95% |
|---|---|---:|---:|---:|---:|---:|---|
| **h5, this build** | level | 450 | 100 | 348 | 2 | **+77** | 62 to 92 |
| h4 | level | 800 | 146 | 651 | 3 | +64 | 54 to 74 |
| h3t | UHO | 377 | 162 | 176 | 39 | +116 | 100 to 133 |

"Level" openings are 374 positions from 176 named human lines that Stockfish scores within 0.40 pawns of equal ([level.epd](tools/level.epd)). RULES.md says contest games start close to level, so this is the relevant row. UHO openings are unbalanced on purpose: fewer draws and larger gaps from the same difference in strength. **The +100 target was reached only on the unbalanced book, by an earlier build of this line. On level openings this build is +77.**

`h3t` and `h4` are earlier steps of the same line, defined below. Matches were stopped by hand to free the machines, so none reached a planned length.

## What changed from Sage 5

| Part | Change |
|---|---|
| Network | `hunter`: 8,833 rows with attacked and defended piece states, 1,024 wide, product of halves, a small second layer (`zdense.py`), eight output groups. 4.50 billion positions, five passes, seed 151226. Weights averaged over the last part of training |
| Evaluation | VNNI path for the second layer, transposition table prefetch, deferred updates kept from Sage 5 |
| Time use | `TM_FALL`: up to 1.6 times longer when the score has fallen since the last depth, three depths earlier or the previous move. `TM_EFFORT`: the best move's share of the work is counted over the whole search, not only the last depth |
| Search | `PAWNHIST`: move history kept per pawn structure. `CORR_MODE`: evaluation corrections also learned from the other pieces and the last two moves, not only pawns. `OPPW`: cut off earlier when the opponent's last move made their position worse. `HINDSIGHT`: revise the previous reduction once the new evaluation is known |
| Numbers | Two rounds of SPSA on 20 search settings, in [params.json](../../../../params.json). Second round: 7,500 games at 4+0.04 |

The trainer began as Codex's remodelled version. The brain designs, the matches and tonight's changes are recorded here.

## How it was built up

Paired 95% ranges, UHO openings. Matches that stopped at a success limit overstate the gain a little.

| Step | Against | Clock | Games | Elo | Range |
|---|---|---|---:|---:|---|
| `hunter` network alone | Sage 5 | 10+0.1 | 1000 | +39.8 | ±12.6 |
| h3: + time use and pawn history | Sage 5 | 10+0.1 | 1000 | +64.3 | 53 to 76 |
| h3 | Sage 4 | 10+0.1 | 1000 | +107.5 | ±11.8 |
| h3t: + first tuning round | h3 | 5+0.05 | 992 | +29.8 | 17 to 43 |
| h3t | h3 | 20+0.2 | 1000 | +41.9 | ±10.9 |
| h4: + `CORR_MODE` | h3t | 5+0.05 | 1335 | +20.1 | 10 to 30 |
| `OPPW` and `HINDSIGHT` | h4 | 5+0.05 | 2400 | +10.6 | 3 to 18 |
| h5: + those and second tuning round | h4 | 10+0.1 | 1624 | +8.4 | -1 to 17 |
| h5 | h4 | 20+0.2 | 749 | +6.5 | -6 to 19 |

h5 is this build. Both h5 matches together: +7.8 (0.5 to 15) over 2,373 games.

## Tried and not used

| Idea | Result |
|---|---|
| Fine-tuning on positions from Sage's own search | Helped a short network (+13.6, 1 to 26). No gain on the long ones: -3.5 (-18 to 11) and 0.0 (-22 to 22), although validation error fell |
| A further million training steps on `hunter`, two learning rates | Training error fell, validation error rose (games set .002395 to .002430 and .002516). Blending with the original improved validation by 0.4%. Not played |
| `apex` network | +24.8 ±13.5 against Sage 5 at 10+0.1, less than `hunter` |
| Short trainings of eleven designs (4 passes, 0.2 billion positions) | The five with full matches lost to Sage 5 by 26 to 40 Elo. Training length mattered more than design |
| Wide AVX-512 registers | No speed gain |
| `DEEPER` | +11.9 (1 to 23) on h3, +4.7 (-7 to 17) on h4 |
| `TM_STABILITY` | +0.4 (-7 to 8) |
| `NEGEXT`, extra correction weight, second TT way, aspiration change | Positive, but too few games to tell |
| Razoring, softer cutoffs, smaller probcut, TT-PV reductions, policy prior | Within 1.5 Elo of zero over 3,100 to 4,700 games each |
| Capture futility | -15.3 (-28 to -2) |

## Checks

- `python -B testing/check_sage6.py`: 24 histories at depth 12, 1,036,367 nodes. A Mac (64-bit ARM) and a Sapphire Rapids server (AVX2 and VNNI) gave the same moves, scores and node counts at every depth.
- 13.1 million incremental evaluations in real searches matched full evaluation.
- On AMD Zen 3, one core: import and compile 23.5 s against the 30 s limit, 477 MiB of memory against 2 GB, legal and in time from a 100 ms clock upward. This was h4, which differs only in `params.json`.
- `python -B testing/package_engine.py`: 82 files, 22,671,659 bytes unpacked, against the 50 MB limit.

## Limits

- Not run on the competition's EPYC 9V74 (Zen 4). The 120+0.5 games ran on rented Intel servers, 19 games on 20 virtual cores.
- Cold import leaves 6.5 s of room on Zen 3. A slower or busy host would cut into that.
- h5 and h4 did not meet on level openings. The gap between their two rows there is within the noise.
- The level openings are ours, not the contest's.
- The training code and full training logs are not in this folder yet, so the network cannot be rebuilt from this record alone.
- The first tuning round and the Zen 3 matches are quoted from their logs. Their games are not in this folder.

## Reproduce

[score.py](tools/score.py) recomputes the game tables from the files in [games](games). [results.jsonl](results.jsonl) holds every match with saved games. Matches used fastchess with `-repeat -games 2 -resign movecount=5 score=800 -draw movenumber=40 movecount=8 score=10 -maxmoves 200`, Python 3.12.3, Numba 0.62.1, NumPy 2.2.6. The opening file for the other matches is UHO_Lichess_4852_v1.
