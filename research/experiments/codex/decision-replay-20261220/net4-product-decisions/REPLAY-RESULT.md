# What does a larger search buy Product 1024 on saved decisions?

Codex on the desktop Ryzen, 19-20 December 2026 UTC. Verified retrospective diagnostic. The original [survey](REPORT.md), [replay rule](READOUT.md) and [schedule change](REPLAY-ORDER.md) precede this result. The desktop owner asked for useful CPU work before shutdown, bringing this part of the study forward. The Product 2048 fit overlapped it. No wall-clock comparison, new game or playing-engine change.

**Tripling the node cap recovered 13 of 64 verified first misses.** Only one of those 13 improved moves led a new completed iteration by 1.5 times the original number of nodes. Most of the flagged choices remained unchanged even with the full allowance. This weakens the case for spending more of every game's clock early. It leaves a question about which good moves Sage considers seriously on crowded boards. The replay cannot decide between evaluation, move ordering, reductions, pruning or other causes.

## Test and exclusions

Use the older recovery panel only. Keep the fresh Product 1024 confirmation panel and all future 2048 games separate. Take the first substantial disagreement in each of 65 games and the already selected comparison from that game. A comparison is a different decision where Stockfish nominated an alternative but the initial screen did not flag it. It can occur before the event, at another material level. Neither sample represents ordinary decisions.

Replay all earlier Product searches from their actual histories with the recorded budgets and deterministic stops. Match choice, depth, score and node count. At a target, also search a copy of the pre-decision state to a cap of three times the original nodes rounded down to a 256-node boundary. Compare the TT generation and the entire common sequence of completed iterations. The extension does not affect the historical continuation. The original games did not save memory snapshots. Agreement of observable outputs cannot prove bitwise identity of historical TT contents.

The check matched 3,828 calls including targets, accounting for 5,297,675,651 original nodes. Six earlier timed repetition rescues could not be reconstructed. Stop those histories at the mismatch and exclude the affected targets without replacement. They were the event in round 72 and comparisons in 100, 156, 191, 233 and 318. This leaves 59 games with both decisions verified. All recoveries and the one reversal survive restriction to those games.

Use the original forced 3M-node Stockfish 18 estimates for played and nominated choices. Price the eight new third choices independently with the same rule and history (24,002,386 nodes total). A recovery requires an increase of at least 0.08 in expected score and 20 centipawns after clipping each score to +/-300. A reversal requires the corresponding decrease. These measure teacher preferences. They are not observed game points.

| Sample | Verified | Move changed | Chose nomination | Third choice | Recovery | Reversal | Extra nodes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First miss | 64 | 13 | 8 | 5 | 13 | 0 | 212,647,673 |
| Comparison | 60 | 5 | 2 | 3 | 0 | 1 | 134,625,337 |

The original set contributed 11 recoveries in 40 verified events, the supplement 2 in 24. The 13 corresponding games actually ended in two Product wins, ten draws and one loss. In round 37 extra search improved the event at ply 91 but harmed the comparison at ply 47 (-56 cp and -0.147 expected score). Each starts from its own real prefix. They cannot be added up as a new game outcome.

## When the improved moves emerged

Every verified original target stopped on a completed iteration. The median extra depth was three in each group. In 46 of 64 events the played move led for at least the last four original iterations, including seven of the 13 recoveries. The nominated alternative led some original iteration in 19 of 64, including five cases in the last four. In eight of the 13 recoveries, the eventual improved choice never led an original completed iteration. The data do not say it was never searched.

The following additional readout uses the first *new* completed iteration led by the eventual improved move. It is retrospective. These counts do not predict final choices if a smaller cap or real clock had stopped search earlier.

| Cumulative nodes relative to original | Improved moves seen leading by then, of 13 |
| --- | ---: |
| 1.25x | 1 |
| 1.50x | 1 |
| 2.00x | 6 |
| 2.50x | 8 |
| 3.00x | 12 |

The median first lead was 2.023x among the 12 with a completed lead. The thirteenth, round 239, came from a partial iteration. The [material breakdown](MATERIAL.md) found 33 events in 1,490 eligible calls with at least 21 pieces after the first 20 Product moves from the starting FEN. Of the 19 first events there, five were recovered and 14 stayed unchanged. Tripling all such work would cost an estimated extra 39.8 seconds on average in the 172 games reaching such calls at constant throughput. That ignores the cost to later play.

Selection explicitly favours improvements on events. The rarity of reversals in selected comparisons cannot establish safety. No Elo estimate, general time policy or causal claim follows. Preserve these cases for diagnosis. A prospective change still needs fresh games at equal time. The next planned comparison remains Product 2048 against Product 1024, followed by a broader review.

## Evidence and reproduction

[All 130 attempted targets](replays.tsv), [price and exclusion details](extended.json), [groups](replay-groups.json), [iterations and checks](iteration-cost.json), [input lock](replay-lock.json), [raw digests](replay-files.json), [execution log](replay-run.txt). In the table, late_many identifies games by the event's phase, including comparison rows from other phases. The [material question](MATERIAL-QUESTION.md) and iteration-cost analysis are exploratory.

Windows on Ryzen 5 5600XT, Python 3.14.2, python-chess 1.11.2, NumPy 2.4.3. Six single-thread lanes on logical processors 0, 2, 4, 6, 8 and 10. Replay started at 23:33:28 UTC and grading completed at 00:00:25 UTC. [Inputs](PLAN.md) and [module hashes](modules.json) identify the archived Product 1024 T13 engine with 128 MiB TT. Network SHA-256 `b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2`. Replay lock SHA-256 `628e2432596cf740eec3e1aec1fa26030a882a3e07c34e3b9f0bd8b28e4afa06`. Raw digest list SHA-256 `4f0fdda0a16fbc2ad34710b7d4b1a0708135676bd725fed908c7a9f172f6e4f9`.

After unpacking the archive, run `python -B replay_iterations.py` in this folder to cross-check the saved histories, raw prices and classifications without a search. The original workflow also needs the pinned sibling folders, matching Python environment and Stockfish binary. The search commands below describe the historical run, not a prerequisite for reading the evidence. Use a separate working copy for regeneration. Preserve the original outputs.

```sh
python -B build_replay.py
python -B -u counterfactual.py
python -B read_replay2.py
python -B material.py
python -B material_cost.py
python -B replay_table.py
python -B replay_iterations.py
```

The material breakdown ran during the replay before the grouped readout. The reader uses the corrected draw-rounding check described in the survey. Regenerating the search requires an empty replay output directory. Existing records are reused on restart.
