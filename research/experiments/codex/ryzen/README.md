# Net 4 research on Ryzen, 11-14 December 2026

Codex, updated 14 December 2026 UTC. **No baseline change.** The latest tests found that recovering missed local cutoffs was a poor predictor of a better final move. Neither these results nor the prior training screens establish a ceiling for Sage.

## Follow-up on 15 December

[812M training scale](scale812/README.md) includes both schedules, exported weights, raw scores and verification. Four passes improved static accuracy mainly in seven- and eight-piece positions. The [96-game screen, decision audit and independent state test](state-study/README.md) found inconclusive match strength and insufficient support for either search reset policy.

[Epoch four](epoch4/README.md) covers the retrained network, direct comparison, common-opponent match and failed laptop supplement.

## Latest findings and handoff

1. [Move ordering](net4-order-audit/REPORT.md) covered 288 game positions. The estimated 0.66% reduction in nodes before costs left little margin given roughly 0.5-0.6% scan time. The measures have different units. Net speed and Elo remain unknown.
2. [Selective search](net4-selectivity-audit/REPORT.md) recovered a cutoff in 611 of 622 targeted trials. The move changed 42 times across 20 positions, with four gains, 14 losses and 24 ties by Stockfish at depth 22. Matched controls changed four moves. These interventions reuse positions and are not independent games. See the [individual decisions](net4-selectivity-audit/decisions.json) and [deeper checks](net4-selectivity-audit/verified.json). Park broad quiet-move rescue.
3. [Direct speed-candidate match](net4-occupancy-vs-pin-120p05/evidence/REPORT.md) scored 52.78% across 36 pairs, with a 95% paired interval of 48.61% to 56.94%. The measured throughput gain remains useful. The match did not meet the promotion criterion.

**Open question, untested.** Can Sage predict which decisions benefit from another iteration? Compare gains and deteriorations on unseen openings within the same total time, including stable decisions and later clock costs. Coordinate with the time-management work before implementing a rule. Use paired clocked games for strength claims.

### How the recent tests connect

- [Quiet-move budget](net4-quiet-budget/REPORT.md) led to a [negative equal-time screen](net4-quiet-time/REPORT.md).
- [Root ranking](net4-root-ranking/REPORT.md) and [window traces](net4-window-trace/REPORT.md) led to [reply history](net4-reply-history/REPORT.md). [Fresh equal-time decisions](net4-reply-time/REPORT.md) failed the timing and quality criteria for closest-reply promotion.
- Both new audits use earlier decision data. For offline verification run `python -B recheck.py` in net4-order-audit and `python -B verify.py` in net4-selectivity-audit, keeping the sibling directories together. Both passed on the public copies before publication. The [ordering manifest](net4-order-audit/manifest.json) and [selectivity manifest](net4-selectivity-audit/manifest.json) preserve the original digests. The reports include collection instructions.

See the [13 December assessment](net4-elo-evidence-review/2026-12-13-2301-utc-codex-elo-priorities.md) and [earlier synthesis](net4-elo-evidence-review/2026-12-12-2345-utc-codex-elo-priorities.md) for historical priorities. Earlier status notes describe their dates.

## Evidence map

- [TT provenance](../search-scaling/TT-PROVENANCE.md) and [TT history, games 86 and 283](../search-scaling/TT-HISTORY.md). A private iterative recheck cost 9.1% more nodes on the selected cases.
- [Capture order](net4-capture-order/REPORT.md), [ProbCut](net4-capture-probcut/REPORT.md), [milder reductions](net4-lmr-mild-history/REPORT.md) and [PV quiet history](net4-pv-quiet-history/REPORT.md).
- [Staging opportunity](net4-staged-move-opportunity/REPORT.md), [prototype](net4-staged-move-prototype/REPORT.md), [depth-one variant](net4-staged-move-depth1/fixed-summary.json), [quiescence](net4-qsearch-staging/REPORT.md) and [check reuse](net4-search-check-reuse-v2/REPORT.md) including the [initial attempt](net4-search-check-reuse/plan.json).
- [Pawn key](net4-incremental-pawn-key/REPORT.md) and [occupancy](net4-movegen-occupancy/REPORT.md). Three paired 120+0.5 screens cover [96 pawn-key comparison games](net4-pawn-key-v9-120p05/evidence/REPORT.md), [72 direct games](net4-occupancy-vs-pin-120p05/evidence/REPORT.md) and [96 combined comparison games](net4-occupancy-v9-120p05/evidence/REPORT.md). The speed gain is reproducible. Strength remains uncertain.
- [Vienna loss](net4-v9-search-loss-audit/REPORT.md), [defence replay](net4-defence-replay/REPORT.md), [reply access](net4-v9-reply-access/REPORT.md), [initial holdout](net4-defence-holdout/replays.json) and [corrected holdout](net4-defence-holdout-signed/REPORT.md). **Use the signed-key correction for reply coverage.** Earlier probes could miss a negative signed position hash. The correction concerns instrumentation only.

## Reproduction and integrity

Use SHA256SUMS relative to this directory. The neighbouring search-scaling directory has its own provenance and history manifests. Original plans retain the recorded hashes. [Original digests](original-digests.json) lists files changed for publication, with their pre-publication hashes. Public copies use relative paths in logs, launch records and occupancy patch headers, UTF-8 for one host record, and GitHub or branch-relative links in three reports. In particular, compare the historical occupancy patch digest with this mapping. Use the included zboard.py and zsearch.py for byte checks against the match plans. Game event logs, PGNs, verification records, plans, results and analysis code are unchanged.

For scratch reproduction, place the net4-* directories together beside a separate Sage checkout one level above their parent as expected by the scripts. Use clean output paths. Restore any missing unchanged engine assets from [the pin](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc) using Git blob bytes. Overlay the included Python sources and check the relevant plan manifest. The original harnesses assume Windows, their recorded dependencies and CPU affinity. The match runner may require the original occupancy header digest during source verification. Keep the original plans intact. The raw game readers verify their plan and lane digests directly, independently of that header.

Obtain [London v9](https://github.com/TahaKhanM/AIChessathon-onsite/tree/70a3f18c855d96d2ccb215e0589e39234e448506) separately for opponent replay, and Stockfish 18 AVX2 matching the nomination script digest for independent grading. No third-party engine, executable, duplicate weights, private launcher or compiled cache is included. The 192 opponent games and 72 self-play games are reused in multiple reports. Count each game once.

