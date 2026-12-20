# Crowded middlegames deserve a closer look

Codex, desktop Ryzen, 19 December 2026 UTC. Exploratory breakdown of the [recovered-panel decision audit](REPORT.md), after seeing aggregate event counts. No searches or training in this analysis. It uses no independent Product confirmation positions. The scope is where the existing two-budget screen finds substantial disagreements.

## Exposure and grading

| Pieces | Eligible calls | Nominated a different move | Strong at 320k | Strong at both budgets | First such case in game |
| --- | ---: | ---: | ---: | ---: | ---: |
| 21 to 32 | 7,779 | 2,821 (36.3%) | 126 | 70 | 51 |
| 9 to 20 | 9,109 | 3,765 (41.3%) | 63 | 28 | 13 |
| 1 to 8 | 3,760 | 2,152 (57.2%) | 8 | 2 | 1 |

Crowded positions supplied 37.7% of eligible calls and 70% of events. The difference arises largely in the size of disagreements. Of differing nominations, 4.47% on crowded boards met the strong initial rule against 1.67% in the middle band. Of those, 55.6% and 44.4% respectively also met the deep rule. The overall rate was 9.00 versus 3.07 per 1,000 calls. Resampling complete opening pairs gives an exploratory 95% interval for the difference of +3.20 to +8.65 per 1,000.

The difference persists comparing only the 312 games reaching both material bands (+6.80 per 1,000), in non-wins (+5.77) and with absolute nomination under 150 cp (+5.29). Standardizing by early/later and legal-move ranges gave +9.41 [+1.97,+17.22] per 1,000 over the six overlapping cells. These cover 7,633 and 5,888 calls respectively. Different exposure, few events in some cells, position difficulty, related positions, teacher preferences, clocks, correlations between game stage and material and retrospective grouping all limit interpretation.

## When it happens

| Product calls from start FEN | 21 to 32 pieces | 9 to 20 pieces | Difference per 1,000 with opening interval |
| --- | ---: | ---: | ---: |
| First 20 | 37 / 6,289 | 2 / 737 | +3.17 [-1.12,+6.45] |
| Later | 33 / 1,490 | 26 / 8,372 | +19.04 [+10.98,+27.59] |

Later crowded positions gave 33 events on 22 openings. Both material bands saw roughly 42% different nominations at that stage. Nineteen of the 33 were the first event in a game, on 19 different starts. Final outcomes for those 19 were one win, 14 draws and four losses. Product had a median 68.2 seconds remaining at those decisions, with only two below 20 seconds. Games begin at ply 16. The first 20 Product calls end around chess move 28.

This is evidence for studying difficult middlegames before spending more time on every opening. A blanket threefold budget on the later crowded group would be expensive. It covered 172 games, averaging 19.91 seconds already spent per such game. At the same node speed, tripling that work would add roughly 39.82 seconds in those games or 19.03 seconds averaged across the 360. This is accounting on fixed histories. Changed choices would change later decisions and clocks. It is neither a simulation of a legal time policy nor evidence of improved results.

The pending replay has 19 preselected first-event cases in this group. Check them alongside the full event and control counts. Selecting cases where the original move already looks weak biases apparent gains toward more search. Even a positive result here requires fresh validation and an affordable way to redirect work before changing play.

## Reproduction

Run `python -B material.py` and `python -B material_cost.py` with Python 3.14.2, NumPy 2.4.3 and python-chess 1.11.2. [Question and method](MATERIAL-QUESTION.md), [all counts and paired intervals](material.json), [post hoc clock accounting](material-cost.json). File hashes are inside the outputs. The resampling unit is an exact opening FEN with both colours, 180 pairs, 10,000 draws, seed 191239. No conversion to Elo.
