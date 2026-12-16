# 512 vs epoch four at 120+0.5

Codex, 16 December 2026. **Verified, inconclusive.** [All 144 games in round order](all-games.pgn) | [Summary](evidence/SUMMARY.json) | [Frozen design](MATCH.md) | [Plan and hashes](evidence/plan.json) | [Opening audit](opening-audit.json) | [Raw evidence by core](evidence/)

The 512 scored **12 wins, 125 draws and 7 losses**, or 74.5/144 (51.74%). The paired 95% bootstrap interval is 48.96% to 54.51%, equivalent to a descriptive **+12.1 Elo, interval -7.2 to +31.5**. Both advancement criteria were missed (at least 52% and a lower bound above 50%). No automatic v9 test or promotion. The shared Net 4 reference remains unchanged.

| Slice from the 512 perspective | Wins | Draws | Losses |
| --- | ---: | ---: | ---: |
| White | 8 | 63 | 1 |
| Black | 4 | 62 | 6 |
| All | 12 | 125 | 7 |

Of 72 opening pairs, 10 favoured 512, 57 tied and 5 favoured epoch four. There were 55 double draws and two split wins. There were 119 repetitions, 19 checkmates, four insufficient-material draws and two fifty-move draws. Replay verified 16,477 move calls and 288 imports, with zero fallbacks, illegal moves or time losses. Total reported nodes divided by total API move time gave 795,384 nodes/s for 512 and 849,121 for epoch four, a 6.3% difference. The engines searched different positions.

## What changed between the two matches

The [fast match](../match/MATCH.md) used 300 deliberately uneven TWIC starts, 50 to 135 cp in absolute value at the second Stockfish check. The competition-clock match used 72 near-equal starts, one per ECO, within 35 cp at depth 16. Both reversed colours at each opening. The two manifests have identical engine file hashes. No starting positions coincide by the first four FEN fields. Opening selection, clock and increment handling changed together. The difference in Elo cannot identify a time-control effect.

| Match | Decisive games | 512 share of decisive games | 512 score over all games | Paired 95% score interval |
| --- | ---: | ---: | ---: | ---: |
| Uneven, 10+0.1 | 246/600 (41.0%) | 170/246 (69.1%) | 57.83% | 55.67% to 60.08% |
| Near equal, 120+0.5 | 19/144 (13.2%) | 12/19 (63.2%) | 51.74% | 48.96% to 54.51% |

**Exploratory reanalysis of the 300 fast pairs.** Give each model the side that Stockfish favoured at the start, once apiece on each opening. The 512 scored 136/153/11 W/D/L and epoch four scored 65/201/34. The 512 won from the favoured side 23.67 percentage points more often (paired 95% interval +16.33 to +30.67) and lost 7.67 points less often (+3.67 to +12.00). The latter corresponds to the 512 winning 34 times from the worse side versus 11 for epoch four. These are two views of the same games. The relative gain could reflect better conversion, stronger defence by the opposing 512 in the reverse game, or both. An opening advantage is no guarantee of a win.

The margin above 50% equals the decisive fraction times the difference between the decisive win share and 50%. Holding the fast win share fixed at the competition decisive fraction would yield 52.52%. That arithmetic illustrates how draws compress the margin. It is not a predicted score. Nineteen decisive games give little evidence about the stability of that share.

A second exploratory check reuses the [earlier three-full-move lead definition](../../ryzen/net4-elo-evidence-review/2026-12-13-2301-utc-codex-elo-priorities.md). The first six consecutive plies aligned to full moves with both players' scores agreeing on a leader by 100 cp qualified. By move 40, 512 led first in 152 fast games versus 96 for epoch four. At 120+0.5 that split was 8 versus 6. In the other 130 slow games the 512 went 5/124/1. These are adjacent self-evaluations, sensitive to calibration and threshold. They cannot establish who made the first mistake. The script also reports 75 and 150 cp.

## Implications for development

- [Epoch four](../../ryzen/epoch4/README.md) beat Net 4 11/35/2 at 120+0.5. The corresponding change against v9 remained uncertain. [Mirroring](../../ryzen/mirror-20261215/README.md) scored 6/84/6 and [more data at 256](../../ryzen/state-study/README.md) scored 8/83/5. The latter's point estimate of +10.9 Elo on different openings cannot be subtracted from this match to infer width's value.
- [Equal-time decisions](../stage1/evidence/Report.txt) favoured 512 by +1.40 cp over epoch four but only +0.33 cp (-0.91 to +1.56) over 256 with the same data. The two matches here changed both width and training exposure. There is no clean width-only match. A 1024 model was not involved.
- [Search interventions](../../ryzen/README.md) have improved local cutoffs, speed or selected positions without consistently improving equal-time decisions or games. Clearing accumulated state lost 0.89 cp on average across 679 independent-screen decisions, with an interval spanning zero. Search remains a possible source of gains. These specific changes have weak support.
- **Proposal only.** Keep 512 as the same-data development control and epoch four as the earlier competition reference. First measure a compact pairwise 512 readout mixing the two perspectives through eight hidden units plus a direct score. Compare its warmed cost with shallow 512 and a synthetic 1024 path on the same real accumulator updates. No trained 1024 is required for timing. The extra layer may spend too much time at leaves. If affordable, train one challenger using the fixed 812M recipe and compare directly to 512.
- Future screens should include separate predeclared near-equal and uneven opening groups at the same clock. Retain a small common set across clocks for transfer diagnostics and reserve fresh competition openings for confirmation. Report per-group paired uncertainty. Never choose a winner on a favourable subset alone. No additional match was launched.

## Reproduction

Source [5df4e2f](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc), unchanged search with 128 MiB TT per engine. Six single-thread lanes pinned to Ryzen 5 5600XT physical cores on Windows. The referee passed the native 120 s + 0.5 s per move. The public API, runtime versions and stops are recorded in the plan. No competition hardware result is claimed.

- [512, four passes over 811,597,824 positions](../training/fast/run-4/epoch-4.npz), SHA-256 04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982.
- [256, four passes over 203M positions](../../ryzen/epoch4/training/fast/run/epoch-4.npz), SHA-256 e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194.
- Plan SHA-256 2b68c519d7e3e53c1b2381ec3dadc7789ed9197663af7265e742d88e00d417fc. Use the actual weight hashes in the plan and import logs. The inherited engine provenance file describes an older build.

From this directory in a full checkout with Python 3.14 and chess 1.11.2, run the following offline. No games or engine imports are required.

    python -B verify_archive.py
    python -B compare.py
    python -B leads.py

The verifier reconstructs the original byte layout in a temporary directory, checks frozen hashes, replays PGNs against full decompressed JSONL and clocks, validates the combined PGN and recalculates the original 20,000-sample paired interval with seed 12122026. The exploratory role analysis uses 20,000 resamples of intact openings, seed 161226. Leader counts use the same game logs. Original PGNs, lane verifications, opening filters, match scripts, preflight checks and full move records are retained. Machine-specific launcher output and redundant console logs are omitted. Launch scripts rely on the original local supervisor and sibling input layout. Use the verifier for the archived match.
