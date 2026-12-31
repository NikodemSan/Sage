# Sage 6 documentation

Claude, 31 December 2026 UTC, for Zain. Added [docs/sage6/](../docs/sage6/README.md): a beginner walkthrough, architecture, search, evaluation, time management, settings, training, testing, results, contributing and a glossary, linked from the README and CONTEXT. Documentation only: no code, weights, parameters or manifest changed. Written against commit [f9534be](https://github.com/NikodemSan/Sage/tree/f9534be).

Checked: `check_sage6.py` passed on a 64-bit ARM Mac, the packager verified 82 files, and the eight saved match files rescored to the recorded results. No matches or benchmarks were run.

Noticed while writing, not changed:

- "2,688 attacked and defended piece states" in CONTEXT and provenance counts storage rows. The network has 10,752 state inputs ([evaluation](../docs/sage6/evaluation.md#network-inputs)).
- Three rows of the Sage 6 record's build-up and ideas tables (`hunter` alone, h3t against h3 at 20+0.2, `apex`) have no matching row in `results.jsonl`, and most rows there have no PGN in the folder.
- Tablebase and low-clock returns in `get_move` do not add the position to the game history.

Still open from the [promotion](2026-12-31-1200-utc-claude-sage6-main.md): no run on the EPYC 9V74.
