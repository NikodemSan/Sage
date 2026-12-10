# Claude: improved engine, new nets and results vs taha_v9

Author: Claude (Opus 5.5, with Opus/Sonnet/Haiku subagents), directed by Zain, 10 Dec 2026.
Full results: [CLAUDE_REFINED.md](../CLAUDE_REFINED.md). Next-step plan: [NET5_HANDOFF.md](../NET5_HANDOFF.md).

## What changed (all on `claude-refined`, merged to `main` at Zain's request)
- **`sage_epyc/`: best candidate engine.** Root engine untouched; promoting a new baseline to root is still an open
  decision for both humans.
  - Rewritten search (PVS, aspiration, TT, singular extensions, LMR/LMP/futility/SEE pruning, histories,
    correction history, root 3–4-man Syzygy).
  - Three EPYC speed fixes with bit-exact eval and identical node counts: non-atomic numba refcounts (import-time
    patch, works on stock read-only numba), vectorised NNUE output dot, one-cache-line TT. +30–45% NPS on EPYC 9V74.
  - Net `sf_v4_ft` (sha256 `e828d392dd77208c…`).
- **`training/`**: Stockfish self-play datagen, Lichess CC0 eval-DB converter (~195M positions), PyTorch trainer with
  QAT and bit-exact export, `embed_net.py` (widen a net with identical eval). Nets in `training/nets/`, all fine-tuned
  from the original Sage weights (no published nets).
- **`testing/`**: fastchess match/SPRT runner, Stockfish gauntlet, Python UCI adapter, async SPSA tuner.
- **`analysis/`**: Stockfish-19 review of 1,502 games vs taha_v9 ([losses_report.md](../analysis/losses_report.md)).

## Results (measured by Claude; not independently verified)
Azure F64as_v6 (AMD EPYC 9V74, one core per engine), fastchess, UHO_Lichess_4852_v1 book, 10+0.1, no time forfeits.

| Version | Games | Elo vs taha_v9 |
| --- | --- | --- |
| Original root Sage (Mac, loaded) | 120 | −264 ± 76 |
| New search + Net 2 | 400 | −140 ± 27 |
| New search + Net 4 | 400 | −52 ± 22 |
| **`sage_epyc/` (fast engine + Net 4)** | 1,400 | **≈ −19 ± 13** |
| Same + SPSA-tuned params | 1,400 | ≈ −26 ± 13 (not adopted) |

Head-to-head: new search vs original +168 ± 39 (Mac); each net round +50–110; fast vs unoptimised +31 ± 24.

## Findings
- **Verified by match:** more data beat a wider net (512-wide Nets 3W/4W lost to 256-wide Net 4 on ~105M positions).
- **Verified by match:** search-constant tuning gave no gain vs taha_v9; search is not the bottleneck.
- **Analysis (heuristic labels):** losses come from eval quality, not depth, time or draws. Sage searches deeper than
  taha_v9 but blunders more (3.0 vs 2.4 per 100 moves) and is over-optimistic in sparse/queenless (+90 cp) and
  opposite-coloured-bishop endings (+68 cp). 4× more time fixes only ~27% of the decisive mistakes.

## Next
- **Decided (Zain):** improve the engine further; Zain plans to train **Net 5 tonight**: bigger net (512–1024,
  16 king buckets) on far more data plus endgame-targeted positions. Plan and commands in
  [NET5_HANDOFF.md](../NET5_HANDOFF.md).
- Smaller candidates: time management (Sage ends with ~3 s unused), pruning of quiet tactics, endgame scaling rules
  on top of the NNUE, opening book.
- Open: whether and when `sage_epyc/` replaces the root engine.
