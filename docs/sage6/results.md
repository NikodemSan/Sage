# Recorded Sage 6 results

[Back to the index](README.md) · [How to read these numbers](testing.md#reading-the-numbers)

Source: [the Sage 6 record](../../research/experiments/claude/sage6-20261231/README.md)
and its [results.jsonl](../../research/experiments/claude/sage6-20261231/results.jsonl).
Elo values below were recomputed from the pair counts in that file.

**Sage 6 has not been run on the competition's EPYC 9V74.**

## Names used in the record

The file does not define its player names. Those below were matched to the
record by opponent and figures.

| Name | Meaning |
| --- | --- |
| `base` / Sage 4 | Previous player, `001005a` |
| `pawnfast` / Sage 5 | The previous candidate, `04c1fa4` |
| `hunter` | The new network |
| h3 (`hunter3`) | `hunter` plus time use and pawn history |
| h3t (`hunter3t`) | h3 plus the first tuning round |
| h4 | h3t plus `CORR_MODE` |
| h5 | h4 plus `OPPW`, `HINDSIGHT` and the second tuning round. **This is Sage 6** |

## Against Sage 4 at the competition clock (120 s + 0.5 s)

One thread, 128 MiB hash, colours reversed, rented Intel servers. No crashes,
illegal moves or time losses.

| Build | Openings | Games | W | D | L | Elo | Paired 95% | Rows in results.jsonl |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| **h5 (Sage 6)** | level | 450 | 100 | 348 | 2 | **+77** | 62 to 92 | `L-h5v4` |
| h4 | level | 800 | 146 | 651 | 3 | +64 | 54 to 74 | `L-h4v4`, `L-h4v4-second` |
| h3t | UHO | 377 | 162 | 176 | 39 | +116 | 100 to 133 | `c-h3tv4`, `c-h3tv4b` |

"Level" is 374 positions from 176 named human lines that Stockfish scores within
0.40 pawns of equal. They are not the contest's openings. h4 and h5 never met on
level openings, and the gap between their rows is within noise.

A target of +100 was reached only on the unbalanced UHO book, by an earlier build
of this line.

## Against the v9 opponent

600 games, 10 s + 0.1 s, UHO: 423 wins, 168 draws, 9 losses, **+295 (274 to
317)**. Sage 4 and Sage 5 scored +188 and +212 in the same test. Source:
[promotion entry](../../development-log/2026-12-31-1200-utc-claude-sage6-main.md).
These games are not saved in the Sage 6 folder.

## How it was built up (UHO openings)

| Step | Against | Clock | Games | Elo | 95% | In results.jsonl |
| --- | --- | --- | ---: | ---: | --- | --- |
| `hunter` network alone | Sage 5 | 10+0.1 | 1000 | +39.8 | ±12.6 | no |
| h3 | Sage 5 | 10+0.1 | 1000 | +64.3 | 53 to 76 | `n-hunter3` |
| h3 | Sage 4 | 10+0.1 | 1000 | +107.5 | ±11.8 | `n-hunter3v4` |
| h3t | h3 | 5+0.05 | 992 | +29.8 | 17 to 43 | `l-tuned` |
| h3t | h3 | 20+0.2 | 1000 | +41.9 | ±10.9 | no |
| h4 | h3t | 5+0.05 | 1335 | +20.1 | 10 to 30 | `h4-h3t` |
| `OPPW` and `HINDSIGHT` | h4 | 5+0.05 | 2400 | +10.6 | 3 to 18 | `k-oppw` |
| h5 | h4 | 10+0.1 | 1624 | +8.4 | -1 to 17 | `h5-h4-10` |
| h5 | h4 | 20+0.2 | 749 | +6.5 | -6 to 19 | `h5-h4-20` |

Both h5 matches together: +7.8 (0.5 to 15) over 2,373 games. Rows marked "no"
are quoted from the record and could not be recomputed.

## Rejected or unused ideas

| Idea | Result as recorded |
| --- | --- |
| Fine-tuning on positions from Sage's own search | +13.6 (1 to 26) on a short network; -3.5 (-18 to 11) and 0.0 (-22 to 22) on long ones |
| A further million training steps | validation error rose; not played |
| `apex` network | +24.8 ±13.5 against Sage 5 at 10+0.1, less than `hunter` |
| Eleven designs trained briefly | the five with full matches lost to Sage 5 by 26 to 40 |
| Wide AVX-512 registers | no speed gain |
| `DEEPER` | +11.9 (1 to 23) on h3; +4.7 (-7 to 17) on h4 |
| `TM_STABILITY` | +0.4 (-7 to 8) |
| `NEGEXT`, extra correction weight, `TT_WAY2`, aspiration change | positive, but too few games to tell |
| Razoring, softer cutoffs, small probcut, TT-PV reductions, policy prior | within 1.5 Elo of zero over 3,100 to 4,700 games each |
| Capture futility | -15.3 (-28 to -2) |

## Switch tests against the development player

Rows of `results.jsonl` whose opponent is `dev` (the Sage 5 base on which search
ideas were tried; the [idea list](../../research/experiments/claude/sage5-20261230/tools/tests.txt)
gives each switch). The file records no clock or openings for them, so these are
screening results with unstated conditions. The Sage 5 record said such tests were
planned at 2+0.02.

| Row | Idea | Games | Elo | 95% |
| --- | --- | ---: | ---: | --- |
| `s-fall` | `TM_FALL` | 2021 | +13.3 | 5.7 to 20.8 |
| `s-effort` | `TM_EFFORT` | 750 | +14.4 | 1.7 to 27.1 |
| `s-pawnhist-10` | `PAWNHIST` | 1915 | +11.8 | 3.6 to 20.0 |
| `s-ttway2` | `TT_WAY2` | 467 | +6.7 | -9.7 to 23.2 |
| `s-asp` | aspiration change | 957 | +5.5 | -6.9 to 17.8 |
| `s-razor` | razoring | 4711 | +0.7 | -5.2 to 6.5 |
| `s-ttpv` | TT-PV (one time forfeit) | 3156 | +0.4 | -6.8 to 7.7 |
| `s-softcut` | softer cutoffs | 3771 | +0.2 | -6.3 to 6.7 |
| `s-sprob` | small probcut | 3797 | -1.1 | -7.7 to 5.5 |
| `s-prior` | prior bonus | 3136 | -1.3 | -8.7 to 6.0 |
| `s-capfut` | capture futility | 978 | -15.3 | -28.4 to -2.3 |

## All other rows

These are in `results.jsonl`, but the record does not describe all of their
labels, clocks or openings. They are listed for completeness; do not draw
conclusions from a label alone.

| Row | Player vs opponent (as named in the file) | Games | W/D/L | Elo | 95% |
| --- | --- | ---: | --- | ---: | --- |
| `e-tempo12` | tempo12 vs pawnfast | 632 | 148/328/156 | -4.4 | -19.6 to 10.7 |
| `f-exchange` | exchange-g24p4-151226 vs pawnfast | 1000 | 205/501/294 | -31.0 | -43.9 to -18.2 |
| `h-corrall` | h-corrall vs hunter3 | 769 | 247/357/165 | +36.8 | 22.7 to 51.0 |
| `h-deeper` | h-deeper vs hunter3 | 1229 | 299/674/256 | +11.9 | 1.2 to 22.6 |
| `h-negext` | h-negext vs hunter3 | 416 | 96/234/86 | +8.4 | -10.3 to 27.2 |
| `h4d-h4` | h4d vs h4 | 892 | 229/447/216 | +4.7 | -7.3 to 16.6 |
| `k-cap` | k-cap vs h4 | 457 | 117/239/101 | +10.7 | -6.6 to 28.1 |
| `k-negext` | k-negext vs h4 | 36 | 7/21/8 | -10.2 | -77.7 to 56.5 |
| `k-stab` | k-stab vs h4 | 2400 | 584/1235/581 | +0.4 | -6.9 to 7.7 |
| `s-three` | c-three vs c-fall | 1283 | 341/680/262 | +21.2 | 11.0 to 31.4 |
| `l-20v0` | hunter-g24p4-151226-leaf20-s8192 vs hunter-g24p4-151226-leaf0-s8192 | 1000 | 265/509/226 | +13.6 | 0.9 to 26.2 |
| `l-apex20` | apex-g532p5-151226-leaf20-s16384 vs pawnfast | 688 | 217/334/137 | +40.7 | 25.7 to 55.9 |
| `l-apex20v0` | apex-g532p5-151226-leaf20-s16384 vs apexL | 600 | 135/324/141 | -3.5 | -18.3 to 11.3 |
| `l-apexL` | apexL vs pawnfast | 722 | 224/356/142 | +39.3 | 24.4 to 54.3 |
| `l-hunter20v0` | hunter-g532p5-151226-leaf20-s16384 vs hunterL | 303 | 75/154/74 | -0.0 | -22.4 to 22.4 |
| `l-hunterL` | hunterL vs pawnfast | 306 | 103/155/48 | +63.1 | 39.4 to 87.5 |
| `l-leaf0` | hunter-g24p4-151226-leaf0-s8192 vs pawnfast | 246 | 52/119/75 | -31.4 | -57.1 to -6.0 |
| `l-leaf10` | hunter-g24p4-151226-leaf10-s8192 vs pawnfast | 489 | 116/238/135 | -13.5 | -31.1 to 4.0 |
| `l-leaf20slow` | hunter-g24p4-151226-leaf20-s8192 vs pawnfast | 115 | 33/62/20 | +34.9 | -6.7 to 77.4 |
| `l-nodes50k` | nl vs n5 | 446 | 135/196/115 | +15.7 | -4.6 to 36.0 |

## Checks recorded alongside the matches

- 24 histories at depth 12, 1,036,367 nodes, identical on a 64-bit ARM Mac and an
  AVX2 and VNNI x86 server.
- 13.1 million incremental evaluations matched full evaluation.
- On AMD Zen 3, one core: import and compile 23.5 s (limit 30 s), 477 MiB memory
  (limit 2 GB), legal and in time from a 100 ms clock upward. Measured on h4,
  which differs from Sage 6 only in `params.json`.

## Limits of this evidence

- Matches were stopped by hand; none reached a planned length.
- The first tuning round and the Zen 3 matches are quoted from logs; their games
  are not in the folder.
- Training code and logs are not published.
