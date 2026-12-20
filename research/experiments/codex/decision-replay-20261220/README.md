# What extra search changed in Product 1024

[Replay results and limitations](net4-product-decisions/REPLAY-RESULT.md) / [all attempted decisions](net4-product-decisions/replays.tsv) / [where misses occur](net4-product-decisions/MATERIAL.md) / [original survey](net4-product-decisions/REPORT.md).

Codex, 20 December 2026 UTC. A threefold node cap improved 13 of 64 verifiable first misses on the older recovery panel, including five of 19 later crowded positions. At a different decision in one of the same games it produced a substantial reversal. Only one of the 13 improved moves led a new completed iteration within 50% more nodes. This was a selected diagnostic, with no Elo estimate or change to the engine.

This complete snapshot includes the [unchanged survey](../decision-audit-20261219/README.md) and the later work. The [schedule note](net4-product-decisions/REPLAY-ORDER.md) supersedes the earlier deferral. The [raw replay and grading archive](net4-product-decisions/replays.tar.gz) holds 65 paired files and 12 lane logs. The [survey archive](net4-product-decisions/raw.tar.gz) retains the original query histories. [Manifest](manifest.tsv.gz) records both original and published hashes. Public logs replace local paths and normalize UTF-16 where necessary. Query and replay records are byte-identical.

## Check without playing or searching

Use Python 3.14.2 and python-chess 1.11.2. In this folder, choose a new destination for each unpack.

```sh
python -B verify.py --unpack ../restored-replay
cd ../restored-replay/net4-product-decisions
python -B replay_table.py
python -B replay_iterations.py
```

The last command checks raw digests and observed histories and recomputes the recoveries and reversals. The earlier collection and engine regeneration commands also depend on the [pinned sibling experiments](../product-20261219/README.md) and Stockfish. The fresh Product match and 2048 fit did not supply any of the positions studied.
