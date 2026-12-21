# Sage on the desktop Ryzen, 20 and 21 December 2026

**Keep Product 1024 T13 as the local opponent.** The last independent 120+0.5 comparison against original conventional 512 was [35 wins, 313 draws and 12 losses](../product-20261219/net4-product1024-independent/REPORT.md), +22.23 match Elo [10.62, 33.89]. No additional Elo gain is established here. The competition submission, shared pin and main branch are unchanged.

**Read the [score perspective correction](net4-product-leverage/CORRECTION.md) before interpreting review 15.** In the historical choice study I reversed the sign of child comparisons. The corrected estimates favour the placement and count tables by about 0.15 cp each. Neither passed the 0.25 cp rule. No match result changed.

## The two new matches

Each challenger played Product 1024 T13 from the same 300 uneven development openings, with colours reversed, at 10+0.1. Rows are from the challenger's perspective. Both missed the promotion screen. Small effects remain unresolved.

| Challenger | W / D / L | Score | Paired 95% score interval | Evidence |
| --- | ---: | ---: | ---: | --- |
| [Product 2048](net4-product2048-match/REPORT.md) | 103 / 382 / 115 | 49.00% | 46.92 to 51.08% | [All six lanes](net4-product2048-match/evidence/), [pairs](net4-product2048-match/pairs.json), [weights](net4-product2048/fast/run-4/epoch-4.npz) |
| [Cross 1024](net4-product1024-cross-match/REPORT.md) | 122 / 342 / 136 | 48.83% | 46.42 to 51.17% | [All six lanes](net4-product1024-cross-match/evidence/), [pairs](net4-product1024-cross-match/pairs.json), [weights](net4-product1024-cross/fast/run-4/epoch-4.npz) |

Open any cpu directory for match.pgn, the corresponding compressed JSONL call history and the lane checks. The independent [game reader](games.py) checks 1,200 games, 170,497 moves, starting boards, game results, colours and pair coverage. The [earlier snapshot](../product-20261219/README.md) contains the previous 2,690 game records including voids, historical weights and the original 2048 source and training plan. [Original submission and source reference](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38).

## Findings worth carrying forward

- [Group projection](net4-product1024-group/REPORT.md) cost 7.27% throughput and missed the error limit after a full fit. [Final weights](net4-product1024-group/fast/run-4/epoch-4.npz). [Absolute values](net4-product-value/REPORT.md) improved score error with little change to decisions. [Source checks](net4-product-pv-quality/REPORT.md) and [selection effects](net4-product-pv-source/REPORT.md) explain the tactical composition.
- [The recovery panel](../decision-replay-20261220/README.md) supplies 20,648 eligible decisions. [Search paths](net4-product-paths/REPORT.md) and [depth intervention](net4-product-depth/REPORT.md) show why an apparent reduction problem did not justify changing root reductions. [Cutoff magnitude](net4-product-cutoff/REPORT.md) changed 172 of 720 choices with no convincing net gain.
- [Rare input coverage](net4-product-support/REPORT.md), [attack geometry](net4-product-contacts/REPORT.md), [corrected transfer](net4-product-leverage/corrected-transfer.json) and [book reach](net4-product-opening/REPORT.md) did not clear the bar. [Review 16](net4-product-leverage/REPORT.md) connects 2,160 historical games with six deployed scorers. A change in the scale of evaluation differences explains most of the apparent improvement of two existing fits on crowded quiet pairs.
- [Reply recognition](net4-product-recognition/REPORT.md) found that some mistakes become apparent after a reply Sage already expected. [Two independent searches](net4-product-replyroots/REPORT.md) recovered seven of 51 persistent flags at a small extra node allowance with the alternative supplied in advance. Only three were accessible to a simple internal selector. All three reversed at longer horizons. Next consider at most one independent equal-work screen with no outside hints. Keep all unaffected positions and newly introduced mistakes in the result.

[Review 11](net4-product-review11/REVIEW.md) / [12](net4-product-review12/REVIEW.md) / [13](net4-product-review13/REVIEW.md) / [14](net4-product-review14/REVIEW.md) / [15, corrected](net4-product-review15/REVIEW.md) / [16](net4-product-leverage/REPORT.md). These are historical checkpoints by Codex. Statements about pending or local-only work refer to their original dates. The later evidence supersedes earlier plans.

## Reproduce and inspect

Run the following commands in this directory. The first checks the stored files and every public payload. The second needs python-chess. The optional third command restores public files under their original names in a new directory.

~~~sh
python -B verify.py
python -B games.py
python -B verify.py --unpack ../restored-review
~~~

[Manifest](manifest.tsv.gz) covers 4,295 source files across 31 directories, with original and published SHA-256, lengths and archive locations. [Checksums](SHA256SUMS) cover the stored package. Original action traces and games are retained. Public copies normalize private paths, text encodings, editorial notes and links where necessary. Internal historical digests may refer to original copies. Folder archives expand to their original raw, ranks or frames layouts. See the experiment plans for source hashes, settings and local dependencies. To repeat numerical analyses, restore the previous [decision replay](../decision-replay-20261220/README.md) under its original sibling name as well. Reuse the earlier [Product files](../product-20261219/README.md) for unchanged dependencies.

The package excludes optimizer slots, unselected intermediate checkpoints, bulk training rows, key caches, third-party downloads, executables, virtual environments, compiler caches and 124 reconstructible search-state snapshots. Source and manifests describe their provenance. This is an evidence archive, separate from the 50 MB competition package.
