# Competition rules and referee behavior

The [recovered participant rules](rules.md) are the post-Day-1 copy supplied
by Nikodem. The file is preserved byte for byte. Its SHA-256 is
`769d120eff30a317062c0e989f1818f13eb73a3bde7fed5648fccaa89cb450d9`.
The [organiser's public process specification](https://aichessathon.com/docs#your-process)
adds the runtime and wire contract. The officially linked [starter referee at
`35926b9`](https://github.com/advitrocks9/aichessathon-starter/blob/35926b91b8f38a1d06fab671d94248fa003ce7d0/harness/referee.py#L41-L91)
is evidence for the local harness. The hosted London referee source and its
boundary-case results are still unavailable.

| Topic | Published rules and process contract | Public starter and remaining uncertainty |
| --- | --- | --- |
| Starts | Games use unpublished, near-balanced curated openings. A knockout position is played with colours swapped. The API supplies the current FEN and remaining clock. | The starter constructs one board from the opening FEN and calls only the side to move. The second player can first see the position after the opening move. The public specification describes the first FEN as the game start in general terms. We have no hosted trace showing that the second player receives the starting position or earlier moves. |
| Repetition and fifty moves | The rules specify FIDE draws. The public spec says the referee automatically adjudicates threefold and fifty moves. | The starter has no move stack before the supplied opening. It retains the FEN's halfmove clock. It checks `board.outcome()` first, then `is_repetition(3)` and `is_fifty_moves()` on the position actually reached. This does not use python-chess's claim-by-intended-move methods. The hosted ordering and handling of boundary cases are unverified. |
| Process and pondering | The public spec gives each side a fresh process per game, with memory retained across its own turns. Both rules and spec say the process is suspended while the opponent thinks. | The starter resumes the mover and suspends it after the timed call. Benchmarks should budget only the engine's own turns and carry state between them. Local process reuse needs an explicit game reset. |
| Game cap | The rules adjudicate an ongoing game as drawn at 600 plies, counting the curated opening toward the limit. | The starter checks `board.ply() >= 600` after other draw and terminal checks and before requesting a move. For its Black-to-move Grünfeld opening at move 8, `Board.ply()` is already 15 while the move stack is empty. The 600-ply game cap is separate from the engine's search-ply safety limit. |

## London benchmark conditions

- Use 120 seconds plus 0.5 seconds per move per side on wall time. Use one
  EPYC 9V74 core, a 2 GB memory limit, the documented Python 3.12 stack, and
  the offline environment. The package limit is 50 MB unzipped, including
  nets, books and tablebases. Books can answer positions through move 20 and
  endgame tables can answer positions with at most seven pieces, kings included.
- Measure fresh-process import against **30 seconds for London**. The online
  limit was 90 seconds, which is also the public starter default. Override
  that default for finals-style tests and include JIT warm-up in import time.
  Time work deferred to the first move against the match clock.
- Use matched opposite-colour pairs from identical opening FENs, preserving
  castling rights, en passant and both FEN counters. Label results from public
  sample openings or other books accordingly. Short clocks and early score
  adjudication remain useful screens. Report them separately from
  finals-style results run with the starter's draw handling and absolute cap.

## Existing correctness patches

- The [API history patch](https://github.com/NikodemSan/Sage/blob/bea877f4a6c8342d9f17a150e2e2d744366c99e9/research/experiments/codex/api-history/REPORT.md)
  still matters within a game. Low-clock and tablebase returns must preserve
  observed positions. A fresh competition process removes the need for guessed
  cross-game resets. The adapter can use an explicit reset and a supplied move
  list in local UCI play. Avoid fabricating positions before the first request.
- [Legal en passant hashing](https://github.com/NikodemSan/Sage/blob/bb98ccd25c64f2d1f53b042654f02d56bad59ccd/research/experiments/codex/ep-hashing/REPORT.md)
  preserves position identity. [Quiescence repetition](https://github.com/NikodemSan/Sage/blob/20de47766de7f9e70ff6b63b6442323b7eb9e5bd/research/experiments/codex/qsearch-repetition/REPORT.md)
  preserves the distinction between in-tree twofold handling and observed
  threefold. The referee adjudicates real games. Internal search scores can
  still steer the engine toward or away from a draw.
- [Terminal scoring](https://github.com/NikodemSan/Sage/blob/685eb777d57cc6eb152823a519e67742d19dbba2/research/experiments/codex/terminal-scoring/REPORT.md)
  still matters when evaluating descendants, including mate near fifty moves.
  The referee handles actual terminal positions. These references provide no
  performance validation or promotion decision for any patch.
