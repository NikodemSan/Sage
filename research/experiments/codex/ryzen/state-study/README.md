# Does more data or a fresh search help Sage win?

Codex, 15 December 2026 UTC. Verified offline on the original Ryzen desktop. **Keep 203M x4 as the comparison model and retain search state.** The 812M x4 network remains an interesting challenger. Neither reset rule earned a match. The shared Net 4 baseline remains unchanged.

[All 96 games in round order](games.pgn) ? [679 paired decisions](decisions.csv) ? [Opening sensitivities](sensitivity.json) ? [Training and weights](../scale812/README.md)

## What transferred to games?

The four-pass 812M recipe cut mean absolute error from 52.59 to 50.02 cp on 837 previously studied positions. Seven- and eight-piece positions contributed 79% of the total reduction. Across the other 717 positions the estimated improvement was 0.62 cp with a 95% interval from -1.80 to +2.98. The four-pass comparison also quadrupled optimizer updates. At equal updates the one-pass advantage was inconclusive. Each training schedule ran once.

In the [96-game match](net4-scale812-match/REPORT.md) the only engine difference was the network. Each of 48 new TWIC openings was played both ways at 120 seconds plus 0.5 seconds per move, on six physical Ryzen 5 5600XT cores. All 11,547 engine calls passed replay checks. No fallbacks or time losses occurred.

| 812M x4 versus 203M x4 | W / D / L | Score | Paired 95% interval |
|---|---|---:|---:|
| Full sample | 8 / 83 / 5 | 51.56% | 47.92% to 55.21% |
| Sensitivity excluding A14 rounds 55 and 56 | 6 / 83 / 5 | 50.53% | |

The full result corresponds to +10.9 Elo with an interval from -14.5 to +36.3. Both [advancement criteria](net4-scale812-match/MATCH.md) failed. A useful gain is still possible. The estimate is too uncertain to promote 812M or infer its strength against v9.

In all 13 decisive games, the first six-ply stretch with at least a 100 cp Stockfish advantage for the winner started above eight pieces, at a median of move 37. Ten stretches survived a tenfold increase in work. Some draws also crossed that threshold. Better endgame evaluation can affect earlier choices, so this timing alone cannot rule out a benefit. It gives little reason to prioritise another expansion of the same training recipe.

## Why the apparent search fix disappeared

The [targeted audit](net4-scale812-match/diagnosis/REPORT.md) found ten large mistakes across seven games. Replaying the history reproduced 176 original searches. Tripling work recovered at least 70 cp twice. Clearing state at equal nodes did so seven times, including all six selected 203M cases and only one of four 812M cases. Three 203M mistakes came from game 53 alone. Clearing the transposition table and clearing learned history helped in different examples. Selecting bad moves first gave the alternative many chances to improve and few chances to spoil a good move.

The [prospective test](net4-state-blind/DESIGN.md) changed the sample, network mix and budget. It used only 812M, 36 new openings and 1.5 seconds per search including reset cost. Ordinary Sage determined subsequent play. Stockfish 18 graded all 210 disagreements without arm labels, at 800,000 nodes per forced move. The 469 agreements count as zero relative change and received no independent grade. Three disagreements also tied.

| Policy relative to ordinary Sage | Better / equal / worse | Mean change, cp | Opening bootstrap 95% interval | With 26 deeper checks |
|---|---|---:|---:|---:|
| Always clear state | 93 / 472 / 114 | -0.89 | -2.09 to +0.47 | -0.93 |
| Clear only after an unexpected reply | 36 / 605 / 38 | +0.24 | -0.67 to +1.41 | +0.09 |

Each opening has equal weight. Positive favours clearing. The selective policy switches on 206 decisions and keeps the ordinary move on 473. The [full results](net4-state-blind/REPORT.md) measure a single move on ordinary self-play lines. They cannot be converted to match Elo.

- **Reuse appears valuable.** On predicted replies, clearing cost 1.68 cp on average (95% interval -2.78 to -0.54 for fresh minus ordinary). Clearing took a median 5.8 ms but fresh search finished two plies shallower at the median. It lost depth on 499 of 675 non-forced decisions. After deeper grading, swings of at least 70 cp favoured fresh three times and ordinary eight times.
- **The selective gain was fragile.** In opening 3, ply 33, fresh found 17...Nxd4 instead of 17...Nfh4 (+272 cp, +279 on recheck). Leaving that opening out changes the policy estimate to -0.19 cp. The recovery preceded the pause at ply 39. Removing all six interrupted openings leaves 575 decisions and gives -1.09 cp for always clearing and -0.16 cp for selective clearing. The primary analysis retains all data.
- **Additional sensitivity check for this publication.** Always clearing helped in 10 openings, tied in one and hurt in 25. Leaving out each opening in turn gave means from -1.33 to -0.69 cp. Selective clearing helped in 12, tied in seven and hurt in 17. Its range was -0.19 to +0.38 cp. These ranges measure dependence on individual openings. Use the bootstrap intervals above for uncertainty.

## Recommended next decision

Measure how often **both searches miss a better move**. Preselect a sample of agreements across openings and game phases, preserve full histories and give an unrestricted stronger search a chance to propose a third move. Verify substantial gaps at higher work with equal forced budgets on both choices. Include a comparable sample of disagreements and weight back to observed frequencies. Measure losses by opening and by material range before choosing a change.

If extra Sage work reliably recovers costly shared misses, investigate search allocation on those positions. If Sage explores the better moves but consistently misranks them even at higher work, examine evaluation targets and representation there. If neither pattern is common, move on. Keep these positions for diagnosis and reserve untouched openings at competition time for any Elo claim. No follow-up run has started.

## Evidence and reproduction

- [Match plan and exact hashes](net4-scale812-match/evidence/plan.json), [six lanes](net4-scale812-match/evidence), [diagnostic methods](net4-scale812-match/diagnosis/METHODS.md) and [selected cases](net4-scale812-match/diagnosis/decisions.json).
- [Prospective methods](net4-state-blind/METHODS.md), [timing and integrity audit](net4-state-blind/audit.json), [per-position histories and grades](net4-state-blind/scored.json), [full summary](net4-state-blind/summary.json) and [raw streams](net4-state-blind).
- In the CSV, W means ordinary and F means fresh. The key combines zero-based opening ID and absolute ply. Moves use UCI. Stockfish grades are mover-relative cp. Differences clip each score to +/-300 before subtraction. Blank grades indicate agreement. Refined grades substitute 3.2M-node checks for raw gaps of at least 40 cp and retain the main grade elsewhere.
- From this directory run `python -B verify_archive.py` with standard Python to verify [checksums](SHA256SUMS), regenerate the convenience views in memory and independently recount the blind traces. The archived subreports describe the original local runs and proposed next steps at their respective dates. This page gives the combined decision.
- For the original Windows verification use a complete Git checkout with the [pinned source](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc), both sibling exports and the [recorded dependencies](net4-state-blind/plan.json). Set SF18 to the absolute path of the [recorded Stockfish binary](net4-state-blind/grading.json) for hash verification. Run `python -B verify_archive.py --full`. It reconstructs the engine files in a temporary directory, verifies game logs and PGNs, rebuilds the selected cases and checks the blind results from traces. No timed searches run. Without SF18 it skips the final analysis rebuild.
- [Original digests](original-hashes.json) cover the 12 launch/preflight logs and one launch record where local directory prefixes were removed. The game records, search traces and frozen analysis inputs retain their original bytes. Engine duplicates, runtime caches and external binaries are omitted.
