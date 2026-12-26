# Where the gains from Product show up in the game record

Codex, 26 December 2026 UTC. Secondary analysis of the published desktop games. This adds a description of the score paths to the earlier [whole-project inventory](../strategy-20261221/METHOD.md). It creates no new game result.

## Finding

The clearest gain under the competition clock is that Product 1024 T13 reached a substantial advantage more often against conventional 512. With fresh near-level starts, the first sustained one-pawn lead belonged to Product in 46 games and 512 in 19. The remaining 295 games all drew. Product won 35 of its 46 and 512 won 12 of its 19. The two conversion rates, 76% and 63%, are based on small and different subsets. Reaching more such positions looks more consequential here. Either better play by the leader or worse defence by the opponent can produce that pattern.

A lead requires four consecutive scored decisions, two from each side, all at least the threshold from the same side's perspective. Both engines score their own positions, at different plies. Their scores correlate and can be biased. A crossing is first detected on the fourth ply. A checkmate eventually creates large scores even when a mistake happened long before. These counts describe when a difference becomes visible and give no independent estimate of objective advantage, exact turning point, best training phase or cause.

| Match | Clock | Games | First leads at 100 cp, trial / reference | Final wins, trial / reference |
|---|---|---:|---:|---:|
| Product vs 512, fresh | 120+0.5 | 360 | 46 / 19 | 35 / 12 |
| Product vs 512, repaired | 120+0.5 | 360 | 50 / 26 | 39 / 14 |
| 512 vs epoch four | 10+0.1 | 600 | 221 / 133 | 170 / 76 |
| Product vs 512 with T13 | 10+0.1 | 600 | 194 / 158 | 141 / 99 |
| Cross vs Product | 10+0.1 | 600 | 179 / 191 | 122 / 136 |
| 2048 vs Product | 10+0.1 | 600 | 173 / 167 | 103 / 115 |
| Shared features vs Product | 10+0.1 | 600 | 157 / 166 | 108 / 112 |

In the fresh match, the excess of first leads was +30, +27, +28 and +27 games across 60, 100, 150 and 200 cp. For 100 cp the paired estimate was +7.50 excess leads per 100 games, 95% interval +3.33 to +11.67. It was -2 games through full move 20, +1 through 30, +15 through 40 and +26 through 50. The repaired match gave +1, +10, +20, +26 at these landmarks. Do not pool the two samples. The fast games start deliberately unbalanced. At 60 cp the Product fast comparison has just three extra first leads. It still has 42 extra wins. At 100 cp, 2048 had six extra first leads yet lost the match on points. A lead proxy would make a poor acceptance rule in isolation.

## Method and checks

[Source and aggregates](leads.json), [per-game records](paths.jsonl.gz), [paired uncertainty](paired.json). Run these scripts, in order, from this folder alongside the other archived study directories.

    python -B leads.py
    python -B lead_pairs.py

The extraction reads the event streams for all 20 comparisons at 120+0.5 or 10+0.1 from [the inventory](../strategy-20261221/matches.tsv), plus [shared features](../product-shared-games-20261221/README.md). There are 5,736 games, 788,508 move events, and 756,475 with a positive search depth and a reported score outside tablebase play. A missing score, zero depth or tablebase resets the consecutive count. The three early API tests with different clocks remain in the earlier inventory. Older legacy summaries without these full move streams stay separate. Openings repeat between studies. Several studies use the same reference opponent. No global rating fit.

The repaired job uses the exact 262 naturally finished games plus 98 replacements. Every replacement was matched by slot, opening and colour against the voided slot. See [original failure](../product-20261219/net4-product1024-recovery/REPORT.md). All included comparisons check game length, alternating sides, colour reversal, opening FEN, move acceptance, original clock and exact W/D/L. This particular analysis does not independently re-grade or re-search the positions. See the game-specific reports for legality checks. Windows, Ryzen 5 5600XT, Python 3.14.2, NumPy 2.4.3.

For each starting position the two signed indicators are summed, with +1 for trial first, -1 for reference first and zero for neither. Resample whole pairs, 20,000 draws using seed 25122617, and divide by games. Confidence intervals are pointwise. Each level in leads.json also decomposes the final win margin arithmetically. Incidence is the difference in number of leads times the mean of each leader's net wins per such game. Realisation is the difference in those rates times the mean lead count. The balance of wins without a lead is the remaining term. The neither group is from the trial perspective. These are retrospective summaries on selected matchups.
