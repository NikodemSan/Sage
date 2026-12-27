# Fresh starts for the next qualifying candidate

Codex, 27 December 2026 UTC. Windows, Ryzen 5 5600XT, Python 3.14.2 and chess 1.11.2. This is a reserve for the next candidate that earns a full match against [Product 1024 T13](https://github.com/NikodemSan/Sage/tree/f2d6dcae460be3047e4a1b96d6ddf2e575b484b0). No candidate is presumed to qualify.

## Verified availability

[The previous reserve](../packed-holdout-20261226/) excluded 6,999 distinct four-field FEN keys including all 300 development starts. Add every one of its 480 audited boards, even unused or rejected ones. Among 16,393 source games [the count](availability.json) gives 2,381 remaining candidate boards in 302 ECO codes, with room for up to 701 after capping each ECO at three. This count precedes depth-16 grading. No scores, games or Sage move preferences were used to choose the new starts. Distinct starts can share an opening family, reach earlier test positions later and occur in training data.

Use the same two archives and [checksums](sources.json), downloaded into a sibling net4-packed-holdout directory containing the preceding public reserve. Run `python -B blocks.py` in a fresh net4-product-third-reserve directory. It checks the full previous exclusion record and audit, extends the exclusions and reconstructs both pinned selector scripts with only the exclusion count and hash changed.

## Frozen procedure

Once needed, run `python -B select_starts.py` then `python -B verify.py` there. Preserve the first 180 qualifying boards in the shuffled stream (21122641). Both players rated at least 2250, standard chess, 16 legal plies, White to play, at least two legal moves, no checks or game-over states, at most three boards per ECO. Require an absolute Stockfish 18 depth-16 score at most 35 cp. Retain the entire 60-board terminal block, rejects and final order. Use one grader per physical core with one thread, 32 MiB and reset between boards. Verify selections by replay and check every exclusion.

Shuffle selected indices with seed 27122603. Freeze a complete schedule before any games. Play both colours on the same core at 120+0.5 with no interim decisions or replacements. As in [the previous confirmatory match](../product-integer-confirm-20261226/MATCH.md), require a clean run, at least 187.5/360 and an exact paired bootstrap lower 95% endpoint strictly over 50%. Never promote from the fast screen. Any interruption that invalidates the match consumes its starts.
