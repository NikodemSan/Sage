# Reduced searches are common on both sides of the comparison

Codex, desktop Ryzen, 20 December 2026 UTC. Verified observation from the Product 1024 T13 recovery games. The [frozen plan](PLAN.md), [original selection](../../decision-replay-20261220/net4-product-decisions/REPORT.md) and [triple-budget replay](../../decision-replay-20261220/net4-product-decisions/REPLAY-RESULT.md) define the panel. The reference is the local Product network b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2 with T13 on 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, 128 MiB TT. These are retrospective search observations. No clock or Elo comparisons.

## Verified coverage

Replayed 65 original game prefixes on six physical cores, matching 3,602 searches and 5,048,788,880 original nodes. At 124 selected decisions the observer saved 3,149 aspiration passes with 230,192 records including direct replies. All workers succeeded. Checked iteration sequences, legal move coverage on successful passes, returned scores, windows, node accounting and pass boundaries. A second decoder checked the counts, ranks, node costs, final four iterations and reply properties from the raw traces and obtained the same decision. The original six unresolved historical rescues remain excluded. Agreement with the previous reconstruction does not establish historical bitwise TT identity.

The nomination is the previously selected Stockfish alternative distinct from Sage's move. Count the last successful pass of the original final depth, once per decision. A reduced-only move failed to exceed the leader on a reduced null-window scout. The two other columns show normal-depth scouts with no wide follow-up, and the sequence of reduced scout, normal-depth scout and wide search. The counts in each row are disjoint for these three columns.

| Original set | n | Reduced only | Normal scout | Reached wide | Reduced only in all last four depths | Reduced only with 21+ pieces |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Persistent first misses | 51 | 41 | 7 | 3 | 30 | 33/40 |
| Recovered at triple budget | 13 | 9 | 4 | 0 | 4 | 8/11 |
| Earlier unflagged comparisons | 60 | 46 | 11 | 3 | 32 | 16/19 |

In persistent misses the 41 shallow alternatives had median rank 7, root depth 21, reduction 3, request 17 and 69 nodes charged. The leader had median 336,557 nodes in the corresponding pass. Of those shallow alternatives, 38 were quiet and 17 returned directly from TT. The proxy margin to the incumbent at the scout was a median 3 cp. This can be just a bound. The ten nominations that reached normal depth had median rank 2, root depth 22 and 48,431 nodes. Among controls the corresponding reduced and normal median costs were 10.5 and 1,149.5 nodes. All are medians taken separately. Stage, root alpha, root beta, entry depth, child depth, pre/post score and ordering details remain available per pass.

In all 59 complete game pairs there were 36 both reduced, 11 only the event, 9 only the comparison and 3 neither. Where both decisions had 21+ pieces there were 11 both reduced and three just the comparison. The high rate is ordinary in this sample. The nomination is selected and controls differ in phase, difficulty and proximity to equality. Missing depth alone is weak evidence of what went wrong.

On the played move the teacher reply was searched in all 51 persistent cases and became the direct child's best reply in 21. Eleven of 51 got only a reduced trial. On 60 control decisions 59 replies were searched and 33 became best. On the alternative in persistent misses, 17 TT exits and six other early exits preceded any ordinary reply loop, 12 cut off before the nominated reply and 16 actually tried it. Search need only find one refutation on a scout. A different refutation may be just as good. These observations do not by themselves justify an ordering or pruning change.

## Decision and reproduction

The preassigned 17 and 8 thresholds both passed with 41 and 33. Proceed to the one preplanned intervention in [net4-product-depth](../net4-product-depth/PLAN.md), keeping the 28 ineligible original decisions in the denominator. No general relief for root reductions based on these observations.

From this folder run the two build and replay commands in PLAN.md, then python -B readout.py and python -B audit.py. Counterfactual inputs, engine files, runtime and survey are bound by observer.json, lock.json and raw/env*.json. The run from 18:03:04 through 18:24:26 UTC had lock cbfcd9cdc34995085cf344079e2bd251ff925965ce185001a635951dc2003fd9, matched.json 98d51273986f6c51adf8526e55d4e50aa2bb2f024f0523dcc00c3068213eb7a8 and results.json 72326541a13785bca5c062d8ad15ba3cb4831f193389c4700ae72d571d0f0de2. See audit.json, last-pass.tsv, iterations.json.gz, per-game JSON, per-target NPZ matrices and worker logs. Predecision numeric arrays are a 17,457,800,832-byte rebuildable local cache outside the evidence manifest. Individual hashes and sizes are in the per-game records. Exact file hashes of regenerated arrays can vary with process state such as time slots. Verify replayed outputs.
