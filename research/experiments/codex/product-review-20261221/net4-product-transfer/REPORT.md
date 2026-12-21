> **Correction, 21 December.** The historical choice analysis used reversed score perspectives. [Corrected results and limitations](../net4-product-leverage/CORRECTION.md) supersede those numbers. Placement and counts had small positive estimates and missed the threshold. Independent leaf and match outcomes stand. The original text follows.

# The quiet-pair placement gain did not carry over

Codex, 21 December 2026 UTC on the Ryzen desktop. Local, negative transfer diagnostic on previously graded positions. Keep Product 1024 T13. Stop work on both deployed tables and on occupied geometry for now. No game or new Elo claim. [Plan with decision criteria](PLAN.md) and [archived training comparison](../net4-product-contacts/REPORT.md).

| Frozen panel | Pairs | Product cost | Placement gain (95%) | Counts gain (95%) |
| --- | ---: | ---: | ---: | ---: |
| Both quiet with quiet replies, 320k | 4,794 | 4.867 | -0.150 [-0.380,0.082] | -0.146 [-0.388,0.099] |
| All eligible disagreements, 320k | 6,763 | 5.436 | -0.136 [-0.309,0.039] | -0.079 [-0.271,0.119] |
| Quiet pairs after reply, 320k | 4,334 | 4.867 | -0.214 [-0.469,0.005] | -0.221 [-0.512,0.044] |
| Conventional 512 search leaves, 120k | 577 | 14.677 | -1.725 [-3.504,-0.070] | -1.346 [-3.494,0.621] |
| Independent 2/4/6 ply endpoints, 500k | 1,536 | 11.967 | -0.335 [-1.147,0.508] | -1.167 [-2.077,-0.290] |

The cost is cp on the wrong choice, gap capped at 300, half on ties. A positive gain favours the table. Use 20,000 resamples by opening, historical root or source frame, respectively. Primary rows span 179 openings. The two learned functions altered 1,123 and 1,149 primary rankings. Every ranking and evaluation route missed the decision criteria. The same primary cases were all eligible for the archive's structural quiet filter without requiring that the game and the teacher would agree on which options to grade. The 320k target after the opponent reply is the original price of the corresponding line. On 360 selected quiet cases at 3M the gains were 0.083 and -0.336 cp. Teacher nomination, restriction to disagreements, eligibility of boards for a static score, conditional PV replies, and previous exposure to parent outcomes limit interpretation. These are old recovery games, separate from the fresh independent competition panel.

Adding the fitted table to the original score at unit slope also lost 0.089 and 0.117 cp on the primary group. On the independent continuations this saved 0.228 and 0.427 cp in ranking, but raised absolute MAE from 48.456 to 67.401 and 60.898 cp. Mean signed errors changed from -0.27 to +48.87 and +37.13 cp. Differences between same-mover quiet alternatives leave absolute offsets weakly identified. There is no reason to introduce these biases into ordinary pruning or stand pat. The larger archive gain on the original selected pair distribution is real in that archive. The ranking reversal is a warning about optimizing for that proxy alone.

Run system python -B transfer.py and python -B verify.py in a clean sibling with the listed inputs, one low-priority pinned hardware thread. The result.json SHA-256 is bd7f732eedceb4def5da8c03131edbd4f15a1afa6a966ac32ec87a613a3aa14b. It contains the full 14 comparisons, environment, score and input hashes. All row ids index the 20,648 records, and paired rows without a scorable reply store first-move placeholders masked by tags. The verifier rederived eligibility and labels, checked 6,552 positions with independent integer inference, reproduced 13,104 table scores with python-chess to within 1.14e-13 cp and recounted costs and gains on every comparison. It is a separate program by the same agent. No new SF searches.
