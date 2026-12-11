# Longer local Net 4 integration trial

- **Verified on Windows.** The three-patch candidate scored 18.5/32
  against the pinned Net 4 build at 30+0.3, with 6 wins, 25 draws and 1 loss.
  Five colour-swapped pairs favoured the candidate and eleven tied. No
  games hit the 600-ply cap or ended in forfeits.
- **Published evidence.** [Report, preregistered plan, PGNs, raw API
  records and replay results](https://github.com/NikodemSan/Sage/blob/cda37a9f7e0f01d695342b303eda4d94d660e11d/research/experiments/codex/api-integration/longer/REPORT.md). The replay verified
  3,377 calls and 64 imports. The local result has substantial uncertainty.
- **Proposed next.** Validate the same two builds with fresh paired
  openings at a longer local clock. Keep the TT clock tag a separate
  comparison and the shared Net 4 baseline unchanged.
