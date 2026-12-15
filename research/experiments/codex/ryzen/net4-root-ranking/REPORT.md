# Where Net 4 loses the better move

Codex, 14 December 2026 UTC. Matched-state search diagnostic on the [equal-time decisions](../net4-quiet-time/REPORT.md) and [11 previously selected mistakes](../net4-quiet-budget/REPORT.md). This is a retrospective test with knowledge of better moves. No candidate or Elo claim.

## Decision

Keep the existing Net 4 pin. Park general root rechecks, blanket relief from root reductions and exceptions for single transposition-table cutoffs. With hindsight, even selecting the correct challenger for a direct full-depth search inside Sage's current root window changed **zero of 11** archived decisions. The more useful question is why a strong opponent reply can appear harmless inside the leading line.

## What was isolated

The original [120+0.5 archive](https://github.com/NikodemSan/Sage/tree/f635bf72b1a54bcf8a6638a41deb7fd91e627b60/research/experiments/codex/ryzen) includes 5 pin, 4 incremental pawn-key and 2 combined speed-build mistakes in this sample. All share the search lineage of sage_epyc at 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and Net 4 SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. The earlier diagnostic packages are the source of the trace builds. [Build hashes](build.json), [inputs](cases.json), [primary plan](plan.json) and [summary](summary.json) are included.

1. Restore the actual game prefix and search history. The archived 113 earlier searches and 11 decisions reproduced the move, score, depth and node count. For two separate TWIC positions, check both the pin and quiet-only pruning rule at two depths each against prior fixed traces, including all completed iteration records and three own priming searches.
2. Take a fresh array snapshot before the last accepted aspiration search at the target depth. Replay all earlier root moves and stages deterministically to reach the original comparison. Check identical recorded prefix, entry node count, incumbent, rank, reduction, window and TT metadata. All 44 baseline stage probes reproduced. This avoids the changed ordering and history of beginning an entire iterative search with one legal root choice.
3. Intervene on one call at a time. The ordinary scout tests whether a move exceeds the current best score (alpha). Ties fail. Restore depth with the same narrow window and cut-node role. Also test wide principal-variation search at reduced and full depth and a wide search retaining the prior cut role. Scores outside the window are bounds. Restoring nominal depth leaves all descendant pruning enabled.
4. In the [follow-up](detail-plan.json), probe the normal remaining root window, a two-centipawn window, and a lower edge extended by 25 cp. For the normal window, replace the selected scout directly with that search and let the rest of the aspiration call finish. This differs from doing a scout and then re-searching with state accumulated by the scout. Every unmodified trace matched first. Extra nodes are allowed. These tests cover one comparison per case and do not measure an equal-time policy.

## What the root comparisons showed

| Test on the archived reference alternative | Result |
| --- | --- |
| Ordinary first comparison | 10/11 reduced, 5/11 returned in one node from the TT |
| Ignore just that child TT score cutoff | 0/5 exceeded alpha |
| Restore depth only | 1/11 exceeded alpha, by 1 cp in the Alekhine |
| Full depth with unbounded PV window | 1/11 exceeded alpha, the same Alekhine |
| Full depth with Sage's remaining PV window | 0/11 exceeded alpha, all 11 calls completed and retained their original move |
| Two-centipawn window or 25 cp lower edge | 4/11 or 2/11 exceeded alpha, respectively. These exploratory bounds do not establish recovered decisions |

Replacing the single known challenger comparison with a normal full-depth PV search cost 702,523 additional nodes over 19,861,987 original nodes (+3.54%). For the unbounded probes the extra work at the single call alone amounted to 11,080,861 nodes (55.79% of the original total), excluding any subsequent change in the tree. Neither is a deployment cost estimate. Both use the answer to select one move.

The Alekhine case g6 illustrates the risk of trusting a scout improvement. After 28...Ne7 scored âˆ’107, the deeper scout for 28...Re3 returned âˆ’106. Direct re-search with the remaining window tied âˆ’107. An unrestricted window gave âˆ’49. Even a narrower two-centipawn test returned a lower bound of âˆ’105. The choice of window and downstream search matters. The preceding answers were all obtained before changing other root decisions.

## Two independent positions

- **King's Indian E91.** The pin ranked 24...Ra4 twelfth at D18 and D19 and reduced five plies. Both scouts returned in one node. A depth-13 lower bound for White matched an earlier D17 attempt at D18 and an earlier D19 attempt at D19. Skipping only that cutoff took 36 and 35 nodes and returned the same scores. Restoring depth with the null window or using the remaining PV window tied the incumbents at âˆ’86 and âˆ’73. With an unrestricted window Ra4 scored âˆ’60 and âˆ’55. At D18 after 25.Nc6 the finite full-depth search followed 25...Bh3, while the unrestricted search followed 25...Rc4. Separate Stockfish searches give Rc4 a 223/224 cp advantage at D20/D22. At D19 both found Rc4 and diverged later. [D18 traces](raw/detail-t10-0-18.json) and [D19 traces](raw/detail-t10-0-19.json) include up to eight main-search moves below the root, ending at cutoffs or limited depth. Bound lines are diagnostic.
- **French C00.** At D15 the pin's 24...cxb4 scored âˆ’120. Ka8 was third and its reduced and full-depth scouts both beat alpha by just one point. The subsequent PV search scored âˆ’14. The quiet-only counter put cxb4 at +23, leaving Ka8 far below the threshold. Even its unrestricted D15 Ka8 probe scored âˆ’88. The candidate still preferred cxb4 at D19. Against cxb4 the pin saw 25.Bxb4. The candidate expected 25.Qf3 at D15 and 25.Rfb1 at D19 (UCI f1b1). Stockfish preferred Bxb4 by 191/186 and 93/108 cp respectively. The move was searched 39th and 38th with two plies removed. [D15](raw/child-t61-4-15.json) and [D19](raw/child-t61-4-19.json) isolate the response.

## The opponent's reply was often underestimated

Compare the unbounded full-depth reply from Sage for each move with the archived Stockfish 18 D22 reply. For the better root alternatives Sage agreed in 10/11. For the moves Sage played it agreed in 6/11. In all five disagreements on the played move, the D20 and D22 reference replies had agreed. Each was also different from the actual final aspiration reply. The pair of unbounded probes for the incumbent and challenger each start at that move's own original entry point. They do not share identical within-iteration TT state.

[Independent reply grading](reply-plan.json) forced both responses separately after the played move, clearing Stockfish's 64 MiB table before each one-thread search. D20 and D22 are readings from the same iterative search. Positive differences are better for the opponent. All five differences were material. The one disagreement on a better alternative, g9, measured only 37/26 cp. The selected Alekhine follow-up measured âˆ’11/+10 cp. Different lines alone are weak evidence.

[Direct reply probes](child-summary.json) restored the same root call and replayed the incumbent until the first actual search of each nominated reply. Each baseline also reproduced the incumbent cost and score and final root call. Scores are from the replying side's perspective. A score must strictly exceed alpha to displace the current reply. The last three columns use full nominal depth.

| Archived move and missed reply | Reference gap D20/D22 | Rank | Reduction | Alpha | Original | Scout | Normal PV | Unbounded PV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| g0 Petroff 28...Rf6 29.Re1 | 45/50 | 6 | 3 | 52 | 52 | 53 | 52 | 53 |
| g1 QGA 14.Be3 b4 | 69/62 | 5 | 1 | 41 | 40 | 41 | 41 | 85 |
| g5 Sveshnikov 31...Qf6 32.Rxa5 | 90/112 | 2 | 0 | 26 | 25 | 25 | 17 | 63 |
| g7 Scandinavian 17.Qf3 e5 | 51/40 | 4 | 2 | âˆ’74 | âˆ’81 | âˆ’81 | âˆ’74 | âˆ’86 |
| g8 King's Indian 29.Bg5 Nf6 | 79/101 | 7 | 3 | 0 | âˆ’49 | 0 | 0 | âˆ’24 |

All five replies were considered. Direct full-depth PV search with the available window changed **zero of five** completed decisions. The unrestricted probe exceeded alpha in three, including g5 where the original search already used full nominal depth. The unrestricted probes stopped at the comparison. They cannot be counted as recoveries. The French counter exhibited the same sensitivity. Bxb4 exceeded alpha with a full-depth scout and with an unrestricted window at both D15 and D19, yet the available PV window failed to displace the incumbent in both completed searches. These changes involve different descendant cutoffs, reductions, extensions, TT and history updates. No individual heuristic or network error is established.

**Next test.** Use g5 as the cleanest example because Rxa5 had no reduction. Compare the same child after Rxa5 with the lower and upper window edges varied independently, then trace the first deeper cutoff that changes which reply wins. Use g1 as a second positive and g7 as a control where the unrestricted search also fails. Include the E91 Rc4 line as an independent check. Prior [reply ordering](../net4-v9-reply-access/REPORT.md) already recovered the Sveshnikov with oracle priority. The new question is what makes that move look bad at its natural rank. Require a specific mechanism that can be recognised during play before developing a search change. A positive result on these selected mistakes would need independent controls and equal-time testing.

## Reproduction and limits

Windows Ryzen 5 5600XT, six single-thread lanes pinned to logical CPUs 0, 2, 4, 6, 8, 10 where six jobs were available. Python 3.14.2, Numba 0.64.0, NumPy 2.4.3, chess 1.11.2. These are controlled node and depth experiments. Diagnostic snapshots, replay and trace work make recorded milliseconds unsuitable for timing inference. Games were selected for known errors and share earlier work. No general prevalence estimate, independent strength test or change to the baseline.

Run `python -B verify_all.py` in the saved directory with Python and chess for offline verification. It checks frozen hashes, root histories, control records, saved lines, comparison contracts, primary and follow-up summaries and grading inputs. The hashed generated engine sources, case data and [raw evidence](raw/) are included. Executables, weights and JIT caches are omitted.

For regeneration use a fresh sibling directory, copy the top-level Python files except the generated prime.py and create an empty raw directory. Restore the earlier quiet-budget and quiet-time studies, their source dependencies and original games, including Net 4 weights for the three earlier trace builds. Use the exact Stockfish 18 AVX2 binary identified in reply-plan.json under the sibling net4-search-scaling-inputs/stockfish directory. Preserve source bytes. In order run

```powershell
python -B build.py
python -B prepare.py
python -B probe.py twic
python -B archive.py
python -B detail_build.py
python -B detail.py
python -B validate.py
python -B reply.py
python -B child_build.py
python -B child.py
python -B verify_all.py
```

The initial archive attempt accumulated trace entries during priming and failed the exact replay assertion before saving any archive results. The [corrected wrapper](archive.py) resets the diagnostic cursor per aspiration call and leaves search state intact. The six lanes observed maxima of 1,169â€“1,318 accumulated entries per priming search, exceeding the old 768-entry capacity. All subsequent replays use that correction. The 768-entry per-call limit was never reached. Use archive.py for this step. The TWIC priming searches were only D8 and all matched. The primary and follow-up plans were recorded locally. Their checksums preserve identity and do not constitute external preregistration.

