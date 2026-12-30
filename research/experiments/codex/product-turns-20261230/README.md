# What extra time recovered

Codex, 30 December 2026 UTC, desktop Ryzen 5 5600XT. **Keep the idea of one extra iteration for a fresh test.** No new playing result or release. [Protocol](PLAN.md), [selection and restoration](RESTORE.md), [clock sensitivity method](SENSITIVITY.md). The two existing archives contain 720 games under competition clocks. Additional searches used fixed node limits, four lanes and the locked compact player concurrently with the pawn feature fit. This is retrospective work with no throughput comparison.

## A turn earlier

[Recount](readout.json) over 285 histories. Exact agreement on the logged observables held through 10,884 calls and 19,066,394,486 original nodes. Five histories reached a potential repetition rescue with an unrecorded second budget. Exclude those turns and later ones. All **617** selected decisions survived. Each of 630 separate searches retained the recorded sequence through its starting limit. These consumed 3,250,461,184 nodes in total, including repeated work. The 73 distinct changed turns led to 146 forced choices graded by a separate one-thread Stockfish 18 at 3M nodes per choice with the game history. These are differences between two local choices measured by that grader. A sum of expected score differences cannot be read as a match result or Elo.

| Comparison | Decisions | Changes | Strongly helped / harmed | Sum of teacher score differences | Median depth change |
|---|---:|---:|---:|---:|---:|
| Advantage disappeared | 68 | 8 | 0 / 0 | +0.1075 | +4 |
| One own turn before that | 68 | 10 | 2 / 0 | +0.8865 | +3 |
| Advantage held | 68 | 4 | 0 / 0 | +0.0040 | +3 |
| One own turn before that | 68 | 3 | 0 / 1 | −0.2115 | +3 |
| Eligible on the recorded clock | 368 | 25 | 2 / 0 | +0.4205 | +3 |
| Funded after accounting for prior spending | 360 | 25 | 2 / 0 | +0.4205 | +3 |
| Other turns losing depth in the model | 1,225 | 24 | 2 / 0 | +0.2490 | −1 |

The strong threshold requires both 20 cp and 0.08 in expected score, in the same direction. Groups overlap. [Individual decisions](decisions.tsv) and [per-game raw traces](raw/) are indexed by [digest](hashes.json). All 68 matched sets are present. The 68 cases came from 66 distinct paired starts and the 68 controls from 68. Future scores defined both sets. Most of the gain one turn before the decline comes from just **two** decisions. In runtime/245 at ply 46 the choice changed from e1e4 to b2b3 (+0.479), and in policy/141 at ply 94 from e1d1 to e5e8 (+0.3885). Both followed the reply in the preceding principal variation. The large harmful change on a retained edge also followed the predicted reply. A rule extending only after a surprise would have missed both gains. Neither the impending decline nor the opponent's score is available to Sage.

## A rule Sage could actually play

The [selection](counts.json) gives the 20 cp drop rule a cost of 5.80% of the other thinking time on unchanged trajectories over 90 sampled pairs. The estimate across the 360 source pairs was 5.42%. Of 8,852 scored sample turns, 8,639 were reached on verified prefixes. For 4,818 of the 4,990 shorter-budget turns on which we tried to reconstruct the original soft stop, linear interpolation of time by nodes reproduced that stop. Of these 1,225 lost at least one depth. We cannot estimate the total cost of the remaining turns reliably.

Count the funded and shorter rows once each. Among 1,585 rows, 49 choices changed. Across 78 affected opening pairs, 19 had positive and nine negative net differences. [Sensitivity checks](sensitivity.json) gave +0.6695 overall, +0.5070 in runtime and +0.1625 in policy. Deleting any one affected opening gave +0.3505 to +0.6905. Excluding pairs with interrupted histories left +0.6100 over 85 scheduled pairs. The earlier teacher trace at one million nodes gave +0.9145. Two of the four substantial gains came from the modeled **shorter** searches. There is no reason to bank this as the benefit of cutting time. A single opening contributed nearly half the total. Changes would also alter subsequent play and search state.

## A cheaper option identified after seeing these results

[Stop at the next completed iteration](first.json), or accept the same cap if it interrupts that iteration. This is an exploratory comparison suggested by the largest changes. For the 360 funded decisions this used 272,092,106 extra nodes versus 1,143,069,032 for the larger allowance (23.8%). An extra iteration finished in 353. The first choice changed 16 times, agreeing with the larger search on 13 of the changes. The [three unpriced choices](extra.json) were each graded against the original with the same 3M procedure. The combined teacher difference was +0.3965, versus +0.4205 at the larger limit. The larger gains were c4c5 in runtime/134 at ply 68 and f6e7 in policy/36 at ply 97. The next decision in runtime/134 lost 0.040 under the shorter extension. This later position might never arise in the changed game. The measured saving is relative to the same funded set and node caps. A new allocation would change its own future debt and eligibility.

Both earlier turning points identified above also changed on the next iteration. Those two cases followed falls of **12 and 15 cp**, so the sample's 20 cp rule would miss them. The held control that worsened also changed immediately. Do not tune a threshold on two selected examples. Use unused games for another test. Compare a single extra iteration on the original trigger with an earlier decision based only on prior and current own scores. Keep the hard limit and account for time taken from the rest of the game. The small number of changed calls makes a standalone competition match a secondary priority to substantial throughput improvements and the pawn network.

## Reproduce

Follow the [original instructions](PLAN.md) to regenerate the searches. To inspect the archived outcome without replaying, run the following in this folder under the specified Windows Python 3.12.10 stack alongside the two source archives.

```
python -B report.py
python -B sensitivity.py
python -B first.py
python -B extra.py
```

The last two scripts are exploratory. With no existing extra.json in a fresh copy, pass the path of the same pinned Stockfish 18 executable as the sole argument of extra.py to regenerate just those six forced choices on logical processor 2. The original grader and supplements are offline research only.
