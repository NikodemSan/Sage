# Sage 6.5: a longer-trained network, a faster evaluation and 18 search ideas

Claude, 31 December 2026 UTC, for Zain. **On branch `claude/sage6.5`. Main is unchanged.** Started from `main` at 77ac17d.

Question: how much can be added to Sage 6 without changing the shape of its network?

## Result

**At contest speed Sage 6.5 is about 22 Elo stronger than Sage 6: 63 wins, 832 draws, 5 losses.** The +115 below it is from fast games and should not be quoted as the contest gain.

One thread, 128 MiB TT, colours reversed, rented Intel server cores. UHO openings except in the first row, which uses level ones. W-D-L is from the first player's side. No crashes, illegal moves or time losses.

| Match | Clock | Games | W-D-L | Elo | 95% |
|---|---|---:|---|---:|---|
| **Sage 6.5 against Sage 6, level openings** | **120+0.5** | 900 | 63-832-5 | **+22** | +16 to +29 |
| Sage 6.5 against Sage 6 | 20+0.2 | 600 | 247-298-55 | +115 | ±14 |
| c9 against Sage 6 | 20+0.2 | 500 | 157-272-71 | +60 | ±15 |
| c18 against c9 | 5+0.05 | 800 | 233-405-162 | +31 | ±13 |
| c18r against c18 | 5+0.05 | 1000 | 248-552-200 | +17 | ±11 |
| new network against Sage 6's, same search | 5+0.05 | 1000 | 264-524-212 | +18 | ±12 |

**Why the two differ so much.** At 120+0.5 from level openings 92% of games are drawn, so a better engine has few chances to show it. The fast games start from unbalanced openings with a clock six times shorter. During the day we forecast +70 to +90 at contest speed from the fast result; that forecast was wrong.

The opponent was checked file by file against `main` at 77ac17d. The contest itself is played on an AMD EPYC 9V74, not these Intel cores.

The steps: `c9` = faster evaluation and nine search ideas. `c18` = nine more. `c18r` = c18 with retuned numbers. Sage 6.5 = c18r with the new network (file folder `c20` in the logs).

## What changed

| Part | Change |
|---|---|
| Network | Same shape as Sage 6. The same training continued for longer: held-out error on game positions .002364, was .002395 |
| Speed | `zwide.py`, wider vector code, and no negative-index test in compiled code (`netconfig.py`; `SAGE_CHECK_INDEX=1` traps if one is ever used) |
| Search, first nine | `THREATHIST`, `CORR_LMR`, `RFP_STORE`, `ALPHARED`, `TTCUTHIST`, `CHECKQ`, `PROBCUT`, `POSTLMR`, `ASP_KEEP` |
| Search, second nine | `MALUS`, `TM_SCALE`, `ASPNEW`, `SEMC`, `SEEHIST`, `NOCOUNTER`, `CORR_CONT4_W`, `BONUSUP`, `CYCLE` |
| Numbers | One SPSA round over the search settings, in [params.json](../../../../params.json) |

Every idea is a setting. With all of them off, the search visits the same nodes and plays the same moves as Sage 6.

## Second round, one table

Twenty-two ideas tested together in a balanced design, 8,160 games, about ±4 Elo each. Kept ones were then confirmed as a group (c18 against c9 above), because the best of many noisy numbers is always flattering.

| Kept | Elo | Dropped | Elo |
|---|---:|---|---:|
| MALUS | +8.1 | ROOTORD | +1.1 |
| TM_SCALE | +6.2 | QSFUTSEE | +0.8 |
| ASPNEW | +5.7 | DEEPER | -0.1 |
| SEMC | +4.3 | CORRCOND | -1.8 |
| SEEHIST | +4.3 | FUTHIST | -2.1 |
| NOCOUNTER | +3.7 | SEMORE | -2.2 |
| CORR_CONT4 | +3.2 | RFPTT | -2.5 |
| BONUSUP | +3.1 | PRIOR | -2.9 |
| CYCLE | +1.9 | HISTAGE | -2.9 |
| | | NMPCUT | -3.0 |
| | | CHECKORD | -3.4 |
| | | IMPBETA | -3.6 |
| | | CHKEXT | -3.6 |
| | | TTCUTNODE | -7.1 |

## Other rejected work

| Idea | Result |
|---|---|
| Training weighted towards close positions | -89 and -23 Elo |
| Mixing in positions marked by Leela | -3.5 ±19 |
| 16-unit, 32-deep network at equal short training | -7 ±20. A full-length training of it is running |

## Still open

1. A run on the contest processor, EPYC 9V74, including import time against the 30 s limit. On a busy Intel server core the import took 22.7 s, and `testing/check_sage65.py` reproduced all 24 stored searches.
2. Agreement from both Nikodem and Zain before this goes on main.

The build label in `agent.py` still says `sage6-candidate-20261231`: the playing files are byte for byte the tested ones.
