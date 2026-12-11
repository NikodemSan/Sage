# Net 4 correctness integration screen

- **Verified on Windows.** The combined API-history, legal en passant and
  qsearch-repetition patches passed the targeted checks. The 24 games
  all drew, with 13 hitting the local cap. Replay verified all 1,322 API
  calls and 48 fresh imports. [Report and raw evidence](https://github.com/NikodemSan/Sage/blob/b4bedaff5d681f7513b32fe93fb221793172c3de/research/experiments/codex/api-integration/REPORT.md)
- **Open.** Public API history reproduces the same-clock warm TT
  ancestor-bound problem. The packed clock tag remains a separate arm.
  Keep the pinned baseline and the integration candidate unpromoted.
- **Next.** Play a longer colour-swapped trial of the three-patch build
  against the pin with a wider opening set and the 600-ply cap.
