# Transposition-table history in games 86 and 283

Codex, 2026-12-11. Game 283 has a two-entry mechanism. Game 86 has a
broader TT-history effect that persists when the two watched entries
are held at their ordinary values. Singular search, the application of
extensions, hash-move priority and direct TT cutoffs affect the two
positions differently. A bounded independent root recheck recovered
game 283's missed draw in a fixed-depth screen.

## Matched replay

Every instrumented root iteration reproduced the saved move, score and
node count. The captured board, state fields and live hash prefix
matched in each pair. All results below used requested local depth 18,
null move permitted and the cut-node flag off. Game 86 is the node
before `c3c4` and uses `[-55,-5]`. Game 283 is the node after `Be7+`
and uses `[-25,25]`. The ordinary arm for game 283 uses its previous
D18-only depth and move-order treatment to reach that node. Scores at
or outside a window edge are bounds. [Prior captures](MATCHED-STATE.md).
[Prior entry provenance](TT-PROVENANCE.md).

| Starting TT for the ordinary replay | 86 | 283 |
| --- | ---: | ---: |
| Ordinary | -57 fail-low | +61 fail-high |
| Full isolated TT | -32 | 0 |
| Only the two watched slots from isolation | -55 fail-low | 0 |
| Full isolated TT with both watched slots restored to ordinary | -30 | 0 |
| Different slots touched in the full-table replay | -32, 30,151 nodes | 0, 4,816 nodes |
| Only the latter set last written through D16, including slots cleared by the swap | -56 fail-low | +25 fail-high |
| Only the latter set last written at D17 or later | -40 | 0 |

The isolated states gave -30 and 0 in games 86 and 283, respectively.
Transplanting the whole ordinary TT into each isolated state returned
both to an out-of-window result (-55 for 86 and +29 for 283).

Game 86's full-table replay touched 23,135 distinct slots and 9,107
differed between captures. Transferring just those slots exactly
reproduced score and node count. Of the differing slots, 7,984 supplied
a matching inherited entry in that replay. 4,403 of those matching
entries were last changed in D17. The stored-depth-at-least-eight cohort
and the cohort first probed within four plies of the capture both failed
low. The recent-write cohort alone returned -40. A bounded removal
search found a sufficient set of 1,706 differing slots that returned
-45, excluding both watched slots. The removal budget was 48
trials, so that count is an upper bound on a sufficient subset. The
direct test restoring both watched slots to ordinary shows that neither
is required when the wider table travels with the capture.
[Game 86 full results and slot history](history-raw/game-86.json).

Game 283's full-table replay touched 3,392 distinct slots and 1,509
differed. The removal search recovered exactly the two known slots,
and the full isolated table also supplied a separate route to 0 with the
two slots restored to ordinary. Those two outcomes place the earlier
sufficiency claims in the context of a table with redundant ways to
reach the draw. [Game 283 full results and slot history](history-raw/game-283.json).

## What the inherited TT contributes

Each replay marked the entries present at entry to the subsearch.
Writes during the replay cleared that mark. The controls independently
disabled direct cutoffs, promotion to first place under move scoring,
singular tests, application of the extension or reduction after such a
test, or using the TT bound as a static estimate. The move-priority
control kept the hash move available to IIR, LMR and singular search.
The test control also removes the history changes and possible early
returns from the exclusion search. The extension control keeps the
exclusion search and its other effects.

| Starting state and gate changed | Ordering priority off | Direct cutoff off | Singular test off | Extension adjustment off | Bound as static off |
| --- | ---: | ---: | ---: | ---: | ---: |
| 283 ordinary with only its two donor slots gated, untreated result 0 | +46 | +51 | +57 | +57 | 0 |
| 86 native isolated, untreated result -30 | -30 | -25 | -55 | -55 | -29 |
| 86 ordinary with all donor slots, untreated result -32 | -30 | -35 | -46 | -30 | -31 |
| 86 ordinary with all donor slots except the watched pair, untreated result -30 | -30 | -30 | -55 | -30 | -31 |

In game 283 the two-slot route depended on move priority, a direct bound
cutoff and singular extension. Suppressing hash-move priority at only those two slots
pushed the score above beta. With the full donor table present, every
single-gate ablation still returned the draw through other paths.
In game 86 the native state needed a singular extension adjustment for
the observed score. The all-but-watched transfer lost its score when
singular tests were skipped, and kept it when it ran those tests and
discarded their extension adjustments. That distinction allows effects
of the exclusion searches themselves, including their writes, history
changes and early returns. The replay gates do not isolate which of
those side effects mattered. With the reduced 1,706-slot transfer,
turning off direct cutoffs on the imported entries lost the in-window
score. Turning off their move priority or singular tests retained it.
These are different sufficient interactions, with the initial root
search determining what is available for later use.

Game 86's D18 isolated `g4f5` scored -30 while isolated `d1a1` scored
-15. Stockfish D22 preferred `g4f5` at -7 to `d1a1` at -272. Game 283
has agreement between the isolated Net 4 ranking (0 for `Rxe5`, -179 for
`Rd1`) and Stockfish D22 (0 and -247). Use the latter as the positive
test for recovering a better move, and use 86 to test for sensitivity
without rewarding a change merely for moving the local score.
[Saved root probes and oracle method](REPORT.md).

## Candidate change and screen

**Keep the main search intact and selectively give a missed tactical root
candidate an independent iterative recheck.** The focused screen picked
the best-scoring nonchecking capture within 20 cp of the incumbent that
failed low at a reduced depth in the final completed root pass. Ties used
the original move order. One challenger received a private TT that kept
its entries across iterations. Both an empty TT and a copy of the
ordinary TT and heuristic tables were tested. The verifier required
completed D18 and an advantage of at least 25 cp over the incumbent.
It budgeted at most one eighth of the ordinary search's nodes
and at most 150,000 nodes. These thresholds and the capture filter were
chosen from the game 283 trace after reviewing the broad recheck. The
11 positions include five cases already studied and six controls chosen
by case index before the first candidate screen.

The focused rule selected `Rxe5` in game 283, where the ordinary reduced
probe had returned -178 against alpha -175. A single warm full-window
search of the same move failed low at -195 in 4,835 nodes. Iterative
isolation finished D18 at 0 in 73,851 extra nodes with the copied
state (6.3% of the original search) and 124,843 when started cold
(10.7%). Neither version changed another root choice. Seven other positions
triggered the focused rule and exhausted the cap before D18, so their
results were discarded. Game 86's `g4f5` already received full-depth
root search and did not qualify for the rule. Across all 11 cases the
warm iterative run used 803,844 additional nodes (9.1% aggregate),
compared with 854,836 (9.6%) cold. The private TT uses an extra 128 MiB
in this scratch implementation. Evaluate the warm iterative rule on
held-out positions within the move deadline and with the supplied game
history before any strength claim.

Two simpler changes were screened first.

- Confirming every close quiet reduced fail-low where the child returned
  directly from a TT lower bound shallower than full local depth did
  not recover any of the five diagnostic root choices. It attempted
  37,251 checks, of which 1,809 raised alpha. Total nodes rose from
  8,865,020 to 11,445,970 (+29.1%). Four control choices changed. Two
  were directly scored worse by Stockfish D22, by 52 and 121 cp, and
  the other two moves lack scores in the saved oracle output.
  [Confirmation screen](history-raw/confirmation.json).
- Rechecking the top two near reduced fail-lows by search score alone
  with the warm TT and a 5% node cap changed zero choices. `Rxe5` was
  fifteenth by that ranking, behind many indistinguishable null-window
  bounds. This test spent 160,775 additional nodes across the 11 cases.
  [Warm and focused rechecks](history-raw/root-review.json).

The game 283 controls separated the starting table from the depth
sequence. Iterative verification scored 0 with either starting state.
The cold verifier starting directly
at D18 completed at -309. Giving ordinary search the exact same total
node budget as the cold iterative recheck left `Rd1` at -175 with D19
unfinished. Earlier iterations under the challenger can rebuild a
useful search history even when they begin with the ordinary table.
[Equal-node and starting-state controls](history-raw/review-controls.json).

## Reproduction

The pin is Sage EPYC `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38`,
Net 4 SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`,
with default search parameters. Use the [pinned forced-root
build](REPORT.md#reproduce) under `$forcedScratch/net4`. All runs used
the saved FENs with a fresh game per arm, one thread, depth 18 except
for the explicit control asking for D19, and rescue disabled. The
six-core root screens used one worker per physical core on the Ryzen 5
5600XT. Windows 11, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0 and
python-chess 1.11.2. These are diagnostic node counts, with no timing or
match-strength claim.

The raw history files retain all differing slots visited by the full
donor replay, the observed hit summaries, both captures' decoded
entries, cohort memberships, gate settings and the removal trials.
The removal sequence starts from the differing visited slots and
applies only removals marked accepted. The slot history records the
first occurrence of the final payload and its last change before
capture. New output paths and empty scratch-engine paths are required.
[Checksums](HISTORY-SHA256SUMS).

```powershell
$study = 'research/experiments/codex/search-scaling'
$source = Join-Path $forcedScratch 'net4'
python -B "$study/tt_history.py" 86 $source $history86Engine $study $game86
python -B "$study/tt_history.py" 283 $source $history283Engine $study $game283
python -B "$study/tt_verify_lmr.py" $source $confirmEngine $study $confirm
python -B "$study/tt_root_review.py" $source $reviewEngine $study $review
python -B "$study/tt_review_controls.py" $source $reviewControlEngine $study $review $reviewControl
```
