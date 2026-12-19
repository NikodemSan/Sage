# Sage research through 19 December 2026

Codex, desktop Ryzen. This is a snapshot of local work on the public research branch. Historical references to unpublished work describe the state when each note was written. Neither the competition submission nor the shared development pin changed.

## Start here

**Product 1024 with T13 is the local reference.** On 180 new paired openings at 120+0.5 against the original conventional 512 package it scored 35 wins, 313 draws and 12 losses. That is 53.19%, or +22.23 match Elo with a whole-opening bootstrap interval of +10.62 to +33.89. This tests the two packages together on one desktop. It cannot isolate the neural change from T13 or establish a rating against the field.

- [Independent competition-clock result and limits](net4-product1024-independent/REPORT.md), [frozen match](net4-product1024-independent/MATCH.md), [all six lanes](net4-product1024-independent/evidence/).
- [Runnable local ZIP](net4-product1024-local/Sage-Product1024-T13-local.zip), [file hashes](net4-product1024-local/verified.json), [Python 3.12 and 3.14 cold-start checks](net4-product1024-ready/REPORT.md). The ZIP is 17,070,026 bytes, SHA-256 `825b146ed72d98a4d48dd5a64bdb98786190d51e16ee6aec58696fa755128301`.
- [Product network training](net4-product1024/REPORT.md), [final weights](net4-product1024/fast/run-4/epoch-4.npz), [conventional 512 history](../width512-20261216/README.md), [architecture notes](../nnue-architecture-review/README.md). Source pin [5df4e2f](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38).
- [Options considered](net4-product-options/OPTIONS.md), [quiet-history rejection](net4-product-search-audit/REPORT.md), [preference training](net4-sibling-train/REPORT.md). [Earlier Ryzen research](../ryzen/).
- In progress at capture on 19 December. [2048 cost and parity](net4-product2048-cost/REPORT.md), [training plan](net4-product2048/PLAN.md) and [decision to play after technical verification](net4-product2048-screen/ORDER.md). The [decision survey](net4-product-decisions/PLAN.md) uses only the older, recovered panel. [Correction](net4-product-decisions/CORRECTION.md) records the first attempt. Prepared analysis scripts do not establish a result.

### Chronological reviews

[1](../../../../development-log/2026-12-17-2033-utc-codex-elo-review-01.md) / [2](../../../../development-log/2026-12-17-2043-utc-codex-elo-review-02.md) / [3](../../../../development-log/2026-12-17-2204-utc-codex-elo-review-03.md) / [4](../../../../development-log/2026-12-18-1145-utc-codex-elo-review-04.md) / [5](../../../../development-log/2026-12-18-1244-utc-codex-elo-review-05.md) / [6](../../../../development-log/2026-12-18-1704-utc-codex-elo-review-06.md) / [7](../../../../development-log/2026-12-18-2202-utc-codex-elo-review-07.md) / [8](../../../../development-log/2026-12-19-1533-utc-codex-elo-review-08.md) / [9](../../../../development-log/2026-12-19-1731-utc-codex-elo-review-09.md) / [10](../../../../development-log/2026-12-19-2131-utc-codex-elo-review-10.md)

## Games

[Game-by-game index](games.tsv) and [termination counts](game-counts.json). Each row gives the PGN path, one-based game number in that file, round, opening, colours, result, trial outcome, termination, plies and start position. Use study and file as well as round when joining logs. Lane directories contain the PGN and the corresponding JSONL events. 42 PGNs, 2,690 records, 353,520 move events. Of those records, 2,592 finished by chess rules, six ended in wire failures and 92 were void. Do not combine scores across these samples.

| Trial and evidence | Clock | W / D / L | Interpretation |
| --- | --- | ---: | --- |
| [Early time spending](net4-frontload-120p05/REPORT.md) | 120+0.5 | 5 / 61 / 6 | Failed the threshold against the pin |
| [T13 on 512](net4-width512-fast-match/REPORT.md) | 10+0.1 | 109 / 382 / 109 | Speed gain, level game score |
| [SPSA settings on 512](net4-width512-spsa-match/REPORT.md) | 10+0.1 | 115 / 372 / 113 | Inconclusive |
| [Product 1024 vs 512, both T13](net4-product1024-match/REPORT.md) | 10+0.1 | 141 / 360 / 99 | Development screen |
| [Interrupted competition trial](net4-product1024-confirmation/evidence/) | 120+0.5 | 24 / 231 / 13 | **Invalid.** Six technical outcomes included in W/L. Another 92 records were void |
| [Replacement slots](net4-product1024-recovery/REPORT.md) | 120+0.5 | 17 / 76 / 5 | Supplemental only. Original and replacements preserved separately |
| [Independent Product 1024 vs 512](net4-product1024-independent/REPORT.md) | 120+0.5 | 35 / 313 / 12 | New openings, T13 in challenger only |

## Reproduce the archive checks

Run these commands in this directory with Python 3.12 or later. They use only the standard library.

```sh
python -B verify.py
python -B check_games.py
python -B verify.py --unpack ../restored-sage-evidence
```

The first checks [stored SHA-256 values](SHA256SUMS) and the [original and public file manifest](manifest.tsv.gz). The second cross-checks every PGN header and final result marker against its JSONL game record, including voids. This is an archive consistency check. Individual studies describe their separate replay checks. The optional last command expands public source copies into a **new** directory with the original relative names. Large logs use gzip. Groups of small files use tar.gz with member names in the manifest.

Source runs are unchanged. Copies omit absolute machine directories, simplify local Python paths and convert UTF-16 logs to UTF-8 where needed. Use the original hash column for frozen plans and the public hash column for these files. Older runs may rely on sibling directories, the local job supervisor, a particular interpreter, pinned openings, trainers, tablebases or external engines. The archive alone cannot reproduce all runs on another machine.

The archive includes played weights, final study exports, code, retained controls, raw decisions, training logs, reports and negative results. [Intermediate model hashes](intermediate-models.json) identify unplayed early exports. Training corpora, bulk derived training arrays, source game collections, private machine state, third-party executables, compiler caches, optimizer snapshots, repeated source data and unfinished output are excluded. Some directories supplement earlier publications and contain only additional files. The 512 and reply-history additions belong with [the original 512 evidence](../width512-20261216/) and [reply-history evidence](../ryzen/net4-reply-history/).

## Directory index

| Directory | Suggested entry point |
| --- | --- |
| [net4-frontload-120p05](net4-frontload-120p05/) | [REPORT.md](net4-frontload-120p05/REPORT.md) |
| [net4-product-decisions](net4-product-decisions/) | [PLAN.md](net4-product-decisions/PLAN.md) |
| [net4-product-opportunity](net4-product-opportunity/) | [REPORT.md](net4-product-opportunity/REPORT.md) |
| [net4-product-options](net4-product-options/) | [OPTIONS.md](net4-product-options/OPTIONS.md) |
| [net4-product-search-audit](net4-product-search-audit/) | [REPORT.md](net4-product-search-audit/REPORT.md) |
| [net4-product-tempo](net4-product-tempo/) | [REPORT.md](net4-product-tempo/REPORT.md) |
| [net4-product-validation](net4-product-validation/) | [PLAN.md](net4-product-validation/PLAN.md) |
| [net4-product1024](net4-product1024/) | [REPORT.md](net4-product1024/REPORT.md) |
| [net4-product1024-confirmation](net4-product1024-confirmation/) | [MATCH.md](net4-product1024-confirmation/MATCH.md) |
| [net4-product1024-cost](net4-product1024-cost/) | [REPORT.md](net4-product1024-cost/REPORT.md) |
| [net4-product1024-export](net4-product1024-export/) | Files |
| [net4-product1024-independent](net4-product1024-independent/) | [REPORT.md](net4-product1024-independent/REPORT.md) |
| [net4-product1024-local](net4-product1024-local/) | Files |
| [net4-product1024-match](net4-product1024-match/) | [REPORT.md](net4-product1024-match/REPORT.md) |
| [net4-product1024-ready](net4-product1024-ready/) | [REPORT.md](net4-product1024-ready/REPORT.md) |
| [net4-product1024-recovery](net4-product1024-recovery/) | [REPORT.md](net4-product1024-recovery/REPORT.md) |
| [net4-product2048](net4-product2048/) | [PLAN.md](net4-product2048/PLAN.md) |
| [net4-product2048-cost](net4-product2048-cost/) | [REPORT.md](net4-product2048-cost/REPORT.md) |
| [net4-product2048-screen](net4-product2048-screen/) | [ORDER.md](net4-product2048-screen/ORDER.md) |
| [net4-reply-history](net4-reply-history/) | Files |
| [net4-sibling-labels](net4-sibling-labels/) | [REPORT.md](net4-sibling-labels/REPORT.md) |
| [net4-sibling-screen](net4-sibling-screen/) | [README.md](net4-sibling-screen/README.md) |
| [net4-sibling-source](net4-sibling-source/) | [REPORT.md](net4-sibling-source/REPORT.md) |
| [net4-sibling-train](net4-sibling-train/) | [REPORT.md](net4-sibling-train/REPORT.md) |
| [net4-width512](net4-width512/) | Files |
| [net4-width512-120p05](net4-width512-120p05/) | Files |
| [net4-width512-adaptive](net4-width512-adaptive/) | [REPORT.md](net4-width512-adaptive/REPORT.md) |
| [net4-width512-attacks](net4-width512-attacks/) | [REPORT.md](net4-width512-attacks/REPORT.md) |
| [net4-width512-book](net4-width512-book/) | [REPORT.md](net4-width512-book/REPORT.md) |
| [net4-width512-clock](net4-width512-clock/) | [REPORT.md](net4-width512-clock/REPORT.md) |
| [net4-width512-common](net4-width512-common/) | [REPORT.md](net4-width512-common/REPORT.md) |
| [net4-width512-depth-live](net4-width512-depth-live/) | [REPORT.md](net4-width512-depth-live/REPORT.md) |
| [net4-width512-depth-rows](net4-width512-depth-rows/) | [REPORT.md](net4-width512-depth-rows/REPORT.md) |
| [net4-width512-fast](net4-width512-fast/) | [REPORT.md](net4-width512-fast/REPORT.md) |
| [net4-width512-fast-match](net4-width512-fast-match/) | [REPORT.md](net4-width512-fast-match/REPORT.md) |
| [net4-width512-frontier](net4-width512-frontier/) | [REPORT.md](net4-width512-frontier/REPORT.md) |
| [net4-width512-influence](net4-width512-influence/) | [REPORT.md](net4-width512-influence/REPORT.md) |
| [net4-width512-joint](net4-width512-joint/) | [PLAN.md](net4-width512-joint/PLAN.md) |
| [net4-width512-k11](net4-width512-k11/) | [PLAN.md](net4-width512-k11/PLAN.md) |
| [net4-width512-match](net4-width512-match/) | Files |
| [net4-width512-packed](net4-width512-packed/) | [REPORT.md](net4-width512-packed/REPORT.md) |
| [net4-width512-pairs](net4-width512-pairs/) | [PLAN.md](net4-width512-pairs/PLAN.md) |
| [net4-width512-pairs-cost](net4-width512-pairs-cost/) | [REPORT.md](net4-width512-pairs-cost/REPORT.md) |
| [net4-width512-pairs-price](net4-width512-pairs-price/) | [REPORT.md](net4-width512-pairs-price/REPORT.md) |
| [net4-width512-phase](net4-width512-phase/) | [PLAN.md](net4-width512-phase/PLAN.md) |
| [net4-width512-phase-cost](net4-width512-phase-cost/) | [REPORT.md](net4-width512-phase-cost/REPORT.md) |
| [net4-width512-policy](net4-width512-policy/) | [REPORT.md](net4-width512-policy/REPORT.md) |
| [net4-width512-quietnet](net4-width512-quietnet/) | [REPORT.md](net4-width512-quietnet/REPORT.md) |
| [net4-width512-regions11](net4-width512-regions11/) | [RESULTS.md](net4-width512-regions11/RESULTS.md) |
| [net4-width512-repetition](net4-width512-repetition/) | [REPORT.md](net4-width512-repetition/REPORT.md) |
| [net4-width512-spsa](net4-width512-spsa/) | Files |
| [net4-width512-spsa-match](net4-width512-spsa-match/) | [REPORT.md](net4-width512-spsa-match/REPORT.md) |
| [net4-width512-trials](net4-width512-trials/) | [ROBUST.md](net4-width512-trials/ROBUST.md) |
| [net4-width512-v9-120p05](net4-width512-v9-120p05/) | Files |
| [net4-width512-validation](net4-width512-validation/) | [PLAN.md](net4-width512-validation/PLAN.md) |
