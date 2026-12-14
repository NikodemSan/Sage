# Net 4 search windows and missed replies

Codex, 14 December 2026 UTC. Local diagnostic follow-up to [root ranking](../net4-root-ranking/REPORT.md). No strength trial or change to the pin.

**Decision.** Keep the current singular-extension and transposition-table (TT) policies. Four of five selected games shared a first depth difference when widening the search, yet suppressing that rule, the related multi-cut, or both at principal variation (PV) nodes changed zero of nine natural decisions for each intervention. One carefully placed window change rescued the Sveshnikov. The same change at nearby settings failed. We lack a reliable trigger available during play.

## The actual search after 31...Qf6

The D22 [Sveshnikov trace](raw/scout-g5.json) starts at the last accepted aspiration search. White's second reply 32.Rxa5 already got full nominal depth. White must beat 26 to displace 32.Nd5. In the ordinary narrow search after 32...Bxe3, the first move 33.fxe3 immediately hits a depth-18 lower bound of 0 for Black against beta -26. Sage accepts it and eventually gets a bound of 25 from 33.Be2. A returned move on a failed search can be extremely misleading. Independent Stockfish 18 forced checks with the game history give White +160/+156 for fxe3 at D20/D22 and a forced mate against White after Be2 at both depths. That bound does not establish that Sage would actually play Be2.

| Single search, then finish the entire aspiration call | Rxa5 scout | Subsequent PV | Black's move and score | Total nodes |
| --- | ---: | ---: | --- | ---: |
| Natural | 25 | absent | Qf6 -26 | 2,069,169 |
| Ignore only immediate TT score cutoff at fxe3 | 25 | absent | Qf6 -26 | 2,069,103 |
| Also restore the ply on Qf3 | 23 | absent | Qf6 -26 | 2,052,827 |
| Also suppress first multi-cut at Qxb4 | 26 | absent | Qf6 -26 | 2,053,939 |
| Change only fxe3 to White [26,100] | 17 | absent | Qf6 -26 | 2,065,348 |
| Change only fxe3 to White [-32000,27] | 27 | 100 | Rd7 -76 | 2,386,632 |
| Change only fxe3 to White [-32000,32000] | 27 | 26 | Qf6 -26 | 2,160,599 |
| Instead widen Rxa5 itself, same cut flag | 63 | 61 | Qf6 -61 | 2,399,604 |

The first bypass exposes a second one-node TT cutoff at depth 16 after 33...Qf3, this time an upper bound of 0 for White. Restoring depth to 17 bypasses that depth test. Then 34.Qxb4 meets the singular multi-cut. Searching that node as well just ties 26. Stockfish grades Qxb4 +154/+166 against Kh2 +2/+2 for White. These are real tactical differences, but no single cutoff explains the root error. Even finding Rxa5 at 61 on re-search leaves the root move unchanged.

Stockfish scores for Black at D20/D22 were -133/-150 for Qf6, -29/-10 for Bxe3 and 0/0 for Rd7. The recovered move is a plausible improvement. The successful wide-lower-edge replay used 317,463 extra nodes (+15.3% of original total) and hindsight to choose the node. The [edge sweep](raw/edge-g5.json) holding White's high edge at 27 recovered Rd7 at 16, -100, -200, -400 and -32000, missing at the other nine settings. The four lowest edges produced identical reply rows, root move, score and cost. They are one position with correlated outcomes.

The [paired boundary checks](raw/boundary-g5.json) explain why a blanket rule is risky. At -61 the Qxb4 multi-cut fires at equality and the Rxa5 scout returns 13. At -62 the first Qxb4 cutoff disappears, the scout returns 27 and re-search falls back to 26. At -63 it returns 13 again. Holding -60 fixed while suppressing that first cutoff changes 13 to 27 then 26. At +16 suppression loses the Rd7 recovery. At -100 the first Qxb4 search already proceeds and the suppression is inactive. The intervention targets the first qualifying key in the aspiration call, which can be a later visit, as at -62. Inspect the recorded first line before attributing a change.

## Why the full-depth PV probes differ

From the exact saved reply entry, keep depth and PV role fixed. Widen one edge at a time to the engine infinity sentinel. Values are from the nominated mover's perspective. Scores at or beyond the specified edges are bounds. The scout column is the original search with its original reduction and cut role.

| Case | Available window | Scout | Available PV | Raise upper | Lower lower | Both |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| g5 Sveshnikov Rxa5 | 26 to 100 | 25 | 17 | 17 | 100 | 63 |
| g1 QGA b4 | 41 to 65 | 40 | 41 | 41 | 62 | 85 |
| g0 Petroff Re1 | 52 to 81 | 52 | 52 | 81 | 52 | 53 |
| g7 Scandinavian e5 | -74 to -56 | -81 | -74 | -74 | -103 | -86 |
| g8 King's Indian Nf6 | 0 to 4 | -49 | 0 | 0 | 4 | -24 |
| French Bxb4 D15 | -23 to 68 | -27 | -26 | 20 | 69 | 27 |
| French Bxb4 D19 | 0 to 57 | -9 | 0 | 19 | 44 | 40 |
| E91 Ra4 D18 | -86 to -44 | -95 | -86 | -86 | -89 | -60 |
| E91 Ra4 D19 | -73 to 14 | -111 | -73 | -73 | -60 | -55 |

In the [g5 PV comparison](raw/windows-g5.json), 156 calls match structurally before the first difference. At 33.fxe3 Black's depth-18 lower bound is 0. Excluding Qf3 gives -35 against the singular threshold -36. The move fails the singularity test. The stored score meets beta -26 so Sage shortens Qf3 by one ply. With the lower edge open it searches depth 17 instead of 16. Reversing only this decision in the finite window raises 17 to 25 and costs 8,935 nodes instead of 1,732. Forcing depth 16 in the wide search changes 63 to 64. The [next divergence](raw/causal-g5.json) after restoring depth occurs after 661 matching calls. After Qxb4 the TT lower bound is 91 at a depth-15 node. The exclusion search returns 107 against 61. Sage returns 61 immediately in the finite window. With the wide window it searches Qxg3+ and the branch returns -111 for Black.

[Matched depth reversals](causal.json) cover four positions and seven windows each, including one point to either side of the TT score threshold and equality. At the available window g1 stays 41 and g0 stays 52. The negative control g7 changes from -74 to a bound of -56, despite the full wide value of -86. In g8 and the French cases the first structural split is in or around quiescence. In [E91 D18](raw/windows-t10-0-18.json) both lines reach Rc4 after Nc6. The first split involves mate-distance bounds versus reverse futility. The finite search eventually prefers Bh3 and the wide one Rc4. At [D19](raw/windows-t10-0-19.json) both choose Rc4. First differing calls do not establish which later decision determines the result.

## Natural decision controls and next step

From unchanged iteration state, turn off only the negative extension at PV nodes, only the singular multi-cut there (continue at neutral depth), or both. Each of the 27 [natural interventions](ablate.json) finished inside the aspiration window with the original move. Aggregate final-call nodes were 2,439,750 ordinary, 2,411,621 depth only, 2,322,323 multi-cut only and 2,384,329 both. Some cases never activate these rules. These totals exclude all prior iterations and cannot predict speed or Elo. Bypassing immediate reply TT returns for g1, g7 and g8 reproduced all three scout scores. Widening the original reply scout at its actual depth changed zero of five final choices.

Secondary forced-PV probes also include cases where an earlier intervention changes the prefix. In g7 two such combinations changed Qf3 to Bg5, graded +59/+60 versus +9/+5, but the earlier state differed and the natural tests kept Qf3. No matched-prefix forced-PV case changed the root move. The [forced grades](grade.json) are single-thread Stockfish 18 with 64 MiB cleared for each move. D20 and D22 are readings from the same search.

**Recommended next screen.** Study when the critical opponent reply first loses priority across earlier iterations. Prior [answer-assisted ordering](../net4-v9-reply-access/REPORT.md) recovered two of seven under the original node cap. Check whether prior best replies, prior full-depth scores or recent changes of principal variation distinguish those misses from correct decisions before the final scout. Include matched correct games and separate openings for confirmation. Stop if there is no discriminating signal. Skip another window-margin tuning run or broad TT bypass. Require independent fixed-time paired games before claiming strength.

## Reproducibility

The [input manifest](capture.json) pins the sibling root-ranking packet, built on sage_epyc 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 with Net 4 SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. Original pin and incremental pawn-key packages are separate. Windows Ryzen 5 5600XT, Python 3.14.2, chess 1.11.2, NumPy 2.4.3, Numba 0.64.0. Up to six one-thread workers on logical CPUs 0, 2, 4, 6, 8, 10. The five archived 120+0.5 mistakes reproduced 69 previous searches. Four checks on two TWIC positions reproduced 12 D8 priming searches. All nine target traces matched, including stages and node counts. No timing inference. These are selected failures and repeated measurements.

Run `python -B verify.py` with the sibling root-ranking packet for offline checks. The [raw records](raw/) include controls, paths, changed calls, results, complete root or reply stages for the corresponding harness and grader lines. The structural comparison uses parent, ply, key, type, depth, cut role, move, stage, rank and reduction, excluding window numbers and outcomes. Paths and trace hashes are retained instead of full arrays. All initial splits were within the 24,000-call trace prefix. Child trace fields are in side-to-move coordinates. The root harness records the caller's original window. For injected windows use tests and entry or line in the scout records. See [instrumentation](instrument.py) and [suppression logic](abuild.py).

Regenerate in a fresh sibling directory with the top-level scripts, empty raw and state directories, the original root-ranking replay dependencies including weights, and the exact sibling Stockfish binary described in that packet. Preserve source bytes. Run in order.

```powershell
python -B capture.py
python -B instrument.py
python -B window.py
python -B causal.py
python -B abuild.py
python -B ablate.py
python -B scout.py
python -B grade.py
python -B edge.py
python -B boundary.py
python -B verify.py
```

The initial depth-check assertion omitted mate-distance clipping of infinite edges. It was corrected and all four cases rerun with their original package selection after an initial pin-only pass. Only the corrected runs are used. An offline comparison of two different input windows checks equivalent output stages separately from exact replay of the same inputs. Plans and hashes are local records, not external preregistration. Weights, state snapshots, binaries and JIT caches stay outside the evidence packet.

