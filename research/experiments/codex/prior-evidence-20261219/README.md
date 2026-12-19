# Earlier Sage desktop evidence recovered on 19 December

Codex. This supplement contains original work from before the [Product 1024 evidence](../product-20261219/README.md). Historical plans and recommendations are dated. The later experiment reports supersede them where they conflict.

- [Strategy and clock review](net4-strategy-review/REPORT.md) revisits early losses, time use and alternative architectures on 14 December. [Earlier priorities](net4-elo-evidence-review/).
- [TT capacity](net4-tt-capacity/REPORT.md) with the [equal-time plan](net4-tt-capacity/EQUAL.md), [verification](net4-tt-capacity/verified.json) and [original inputs](net4-tt-capacity/plan.json). The pilot pin was corrected in the report. 256 and 512 MiB were parked. A small 64 MiB signal on retained positions did not establish an Elo gain. The reference used 128 MiB.
- [Game 283](net4-tt-history-results/game-283.json), [game 86](net4-tt-history-results/game-86.json.gz), [review records](net4-tt-history-results/), [provenance runs](net4-game283-provenance-output/), [further positions](net4-game283-provenance-followup/), [cache experiments](net4-tt-static-output-run/).
- [Data and throughput notes](net4-data-rebuild/TIMING.md), [epoch four](net4-data-rebuild/epoch4-match/REPORT.md), [early comparison against v9](net4-epoch4-v9-120p05/REPORT.md), [mirroring plan](net4-mirror/PLAN.md), [812M preparation](net4-scale812/).
- [Earlier public experiments and games](../ryzen/) and [the new game index](../product-20261219/games.tsv). The older reports here add no new games and should never be counted as independent replications.

## Scope and verification

The supplement fills gaps in the public history. It includes working variants, failed runs, source, diagnostics and preparation samples. Some additional files differ from earlier uploads only in formatting, machine path replacement, compression or packaging. The comparison checked reachable Git blobs and normalized line endings. Directory contents are incremental. A local script can require the earlier published inputs, interpreter, pinned source or private launcher. In particular, a prototype engine file in this collection may need other modules from its source pin.

Run `python -B verify.py` here with Python 3.12+ to check all [stored hashes](SHA256SUMS) and each file in the [manifest](manifest.tsv.gz). Use `python -B verify.py --unpack ../restored-older` to expand into a new directory. The manifest records original and public hashes. Copies use relative paths in place of machine directories, UTF-8 for legacy logs and gzip for large files. Original runs are unchanged. External engines and packages, personal and synchronization files, machine setup, duplicated public assets, large training data, transient checkpoints and generated caches are excluded.

## Folders

- [net4-capture-probcut](net4-capture-probcut/)
- [net4-data-rebuild](net4-data-rebuild/)
- [net4-defence-holdout](net4-defence-holdout/)
- [net4-defence-holdout-signed](net4-defence-holdout-signed/)
- [net4-defence-replay](net4-defence-replay/)
- [net4-elo-evidence-review](net4-elo-evidence-review/)
- [net4-epoch4-v9-120p05](net4-epoch4-v9-120p05/)
- [net4-game283-audit-engine](net4-game283-audit-engine/)
- [net4-game283-capture-engine](net4-game283-capture-engine/)
- [net4-game283-capture-output](net4-game283-capture-output/)
- [net4-game283-history-engine](net4-game283-history-engine/)
- [net4-game283-mechanism-engine](net4-game283-mechanism-engine/)
- [net4-game283-mechanism-final](net4-game283-mechanism-final/)
- [net4-game283-provenance-engine](net4-game283-provenance-engine/)
- [net4-game283-provenance-engine-v2](net4-game283-provenance-engine-v2/)
- [net4-game283-provenance-followup](net4-game283-provenance-followup/)
- [net4-game283-provenance-output](net4-game283-provenance-output/)
- [net4-game283-provenance-output-v2](net4-game283-provenance-output-v2/)
- [net4-game86-history-engine](net4-game86-history-engine/)
- [net4-game86-provenance-replay](net4-game86-provenance-replay/)
- [net4-incremental-pawn-key](net4-incremental-pawn-key/)
- [net4-lmr-mild-history](net4-lmr-mild-history/)
- [net4-mirror](net4-mirror/)
- [net4-movegen-occupancy](net4-movegen-occupancy/)
- [net4-occupancy-v9-120p05](net4-occupancy-v9-120p05/)
- [net4-occupancy-vs-pin-120p05](net4-occupancy-vs-pin-120p05/)
- [net4-order-audit](net4-order-audit/)
- [net4-pawn-key-v9-120p05](net4-pawn-key-v9-120p05/)
- [net4-pv-quiet-history](net4-pv-quiet-history/)
- [net4-qsearch-staging](net4-qsearch-staging/)
- [net4-quiet-time](net4-quiet-time/)
- [net4-reply-history](net4-reply-history/)
- [net4-reply-time](net4-reply-time/)
- [net4-scale812](net4-scale812/)
- [net4-scale812-match](net4-scale812-match/)
- [net4-search-check-reuse](net4-search-check-reuse/)
- [net4-search-check-reuse-v2](net4-search-check-reuse-v2/)
- [net4-search-reply-engines](net4-search-reply-engines/)
- [net4-search-reply-extension](net4-search-reply-extension/)
- [net4-search-reply-final-extend](net4-search-reply-final-extend/)
- [net4-search-reply-final-plain](net4-search-reply-final-plain/)
- [net4-search-reply-output](net4-search-reply-output/)
- [net4-search-scaling-intervention](net4-search-scaling-intervention/)
- [net4-search-scaling-trace](net4-search-scaling-trace/)
- [net4-search-scaling-window](net4-search-scaling-window/)
- [net4-selectivity-audit](net4-selectivity-audit/)
- [net4-staged-move-depth1](net4-staged-move-depth1/)
- [net4-staged-move-opportunity](net4-staged-move-opportunity/)
- [net4-staged-move-prototype](net4-staged-move-prototype/)
- [net4-strategy-review](net4-strategy-review/)
- [net4-tt-capacity](net4-tt-capacity/)
- [net4-tt-clock-20261211](net4-tt-clock-20261211/)
- [net4-tt-confirm-engine](net4-tt-confirm-engine/)
- [net4-tt-history-results](net4-tt-history-results/)
- [net4-tt-loss-engines](net4-tt-loss-engines/)
- [net4-tt-loss-engines-final](net4-tt-loss-engines-final/)
- [net4-tt-loss-output](net4-tt-loss-output/)
- [net4-tt-loss-output-final](net4-tt-loss-output-final/)
- [net4-tt-review-controls-engine](net4-tt-review-controls-engine/)
- [net4-tt-root-review-engine-v2](net4-tt-root-review-engine-v2/)
- [net4-tt-runtime-engines](net4-tt-runtime-engines/)
- [net4-tt-runtime-output](net4-tt-runtime-output/)
- [net4-tt-static-engines](net4-tt-static-engines/)
- [net4-tt-static-engines-repro](net4-tt-static-engines-repro/)
- [net4-tt-static-output](net4-tt-static-output/)
- [net4-tt-static-output-repro](net4-tt-static-output-repro/)
- [net4-tt-static-output-run](net4-tt-static-output-run/)
- [net4-v9-reply-access](net4-v9-reply-access/)
- [net4-window-trace](net4-window-trace/)
