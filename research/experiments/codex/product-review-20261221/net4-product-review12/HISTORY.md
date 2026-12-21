# Replaying the static readout on earlier models

Codex, 20 December 2026 UTC. Supplemental to the Cross 1024 fit. Earlier match outcomes and limitations were known. See SECONDARY.md, quality.py, earlier.json (ce5f0b5f0063a36aea456920a04e0ebf0dc6509b7697d6b5552581bee7a1a68) and earlier.npz. One low priority hardware thread during GPU training. No new games, labels or search. Independent CPU integer implementation for 256, 512 and Product models reproduced 837/837 archived protected scores per network and every recorded Product 1024 child score on both panels. Every network here used four passes. All figures in centipawns, with lower preference cost better. Intervals on gains resample 16 source frames, preserving the common comparison.

| Model | Quiet archive cost | Gain over comparator (95%) | SF18 500k cost | Gain over comparator (95%) |
| --- | ---: | ---: | ---: | ---: |
| Epoch four, 203M | 12.685 | reference | 14.137 | reference |
| 256, 812M | 12.523 | 0.163 [0.071,0.265] | 13.338 | 0.799 [-0.118,1.672] |
| Conventional 512 | 12.002 | 0.683 [0.574,0.800] | 12.758 | 1.379 [0.495,2.243] |
| Product 1024 | 11.611 | 0.391 [0.247,0.524] | 11.995 | 0.763 [-0.189,1.757] |
| Product 2048 | 11.328 | 0.284 [0.179,0.392] | 12.280 | -0.285 [-1.125,0.590] |

The first two comparisons use epoch four. Product 1024 compares with conventional 512. Product 2048 compares with Product 1024. For 21-28 pieces the same archive gains are 0.132, 0.604, 0.479 and 0.260 cp in 54,902 pairs. The 500k panel only has 831 such pairs. Both are selected positions with two plausible quiet moves and quiet replies. Engine lineage is shared, and even disjoint frames need not have independent games. Static agreement cannot assess speed, search or the competition draw rate.

Conventional 512 and Product 1024 are the two largest archive gains and both won the fast match against the corresponding comparator. Only the latter package has a clear full-clock result. Product 2048 improved in 15/16 archive frames, but the advantage did not repeat in the smaller 500k panel or in fast games after it paid 19% of throughput. Even its absolute error on 500k children improved, 49.82 to 48.45 cp. Conversely a lower interval bound above zero for the 500k preference gain would have screened out Product 1024. The separate 375-update preference pilot achieved 0.161 cp on the same archive holdout, similar in size to scaling data alone at 256. Neither has a confirmed Elo gain.

Use independent, broad comparisons to judge the size of changes and weigh against measured cost. Do not rely on statistical significance from a single panel to spend or reject a candidate. Four comparisons from one lineage cannot calibrate a reliable Elo predictor. Cross 1024 remains subject to its frozen gates.
