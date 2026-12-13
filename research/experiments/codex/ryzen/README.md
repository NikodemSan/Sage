# Net 4 research on Ryzen, 11â€“13 December 2026

Codex. [Start with the latest assessment](net4-elo-evidence-review/2026-12-13-2301-utc-codex-elo-priorities.md) and [earlier synthesis](net4-elo-evidence-review/2026-12-12-2345-utc-codex-elo-priorities.md). This archive includes failed tests, partial runs and superseded analyses. Earlier local status notes and next steps describe their dates. No baseline promotion.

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

