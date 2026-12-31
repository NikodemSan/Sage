# Sage 6 documentation

Sage is a chess engine written in Python, with the fast parts compiled by
[Numba](glossary.md#numba). **Sage 6** is the build at the root of `main`
(promoted on 31 December 2026).

These pages describe the code as of commit
[`f9534be`](https://github.com/NikodemSan/Sage/tree/f9534be). Line links point at
that code; if a file has changed since, search for the function name.

## One-page summary

| Question | Answer |
| --- | --- |
| What goes in and out | A position in [FEN](glossary.md#fen) and the clock in milliseconds go in; one move in [UCI](glossary.md#uci) form comes out: `agent.get_move(fen, time_left_ms)` |
| How it picks a move | It [searches](search.md) many possible futures and [scores](evaluation.md) the positions at the ends |
| How it scores a position | A [neural network](evaluation.md) on top of a simple material and piece-square count, plus a few hand-written adjustments |
| Endings | With 3 or 4 pieces and no castling rights it reads the answer from [tablebases](glossary.md#tablebase) |
| Hardware use | One thread. The hash table alone is 128 MiB |
| Strength | +77 [Elo](glossary.md#elo) (paired 95% range 62 to 92) against Sage 4, at 120 s + 0.5 s per move, from near-level openings, 450 games |
| Main open risk | **Not run on the competition processor (AMD EPYC 9V74).** Start-up time and speed there are unknown |

## Who should read what

| You are | Start with | Then |
| --- | --- | --- |
| A chess player, new to programming | [How it thinks](how-it-thinks.md) | [Glossary](glossary.md) |
| Changing the search | [Search](search.md), [Settings](settings.md) | [Contributing](contributing.md), [Testing](testing.md) |
| Changing the network or evaluation | [Evaluation](evaluation.md), [Training](training.md) | [Contributing](contributing.md#swap-a-network) |
| Reviewing a claim about strength | [Results](results.md) | [Testing](testing.md#reading-the-numbers) |
| New to the code | [Architecture](architecture.md) | [Time management](time-management.md) |

## All pages

1. This index
2. [How it thinks](how-it-thinks.md): one move from start to finish
3. [Architecture](architecture.md): files, data flow, memory, start-up, processors, limits
4. [Search](search.md): every search feature, in the order it runs
5. [Evaluation](evaluation.md): the network and the hand-written terms
6. [Time management](time-management.md): how the clock is spent
7. [Settings](settings.md): every parameter and switch
8. [Training](training.md): what the records say, including what failed
9. [Testing](testing.md): checks, packaging, matches, reading results
10. [Results](results.md): every recorded Sage 6 match and rejected idea
11. [Contributing](contributing.md): changing things safely, and known traps
12. [Glossary](glossary.md): chess engine words in plain English

## Version history

"Sage 1" to "Sage 6" are the names these pages use. Older records use other names
(Stage3ER2, `sage_epyc`, Product 1024, T13). "T13" is a label from the research
records for a set of speed changes in the engine.

**Do not add the Elo figures together.** Each row has its own opponent, openings,
clock and machine. "UHO" openings are unbalanced on purpose, which enlarges gaps;
"level" or "near-level" openings are close to equal, like the competition's.

| Name | What it is | Measured strength, with conditions |
| --- | --- | --- |
| Sage 1 | The original contest build, kept in [archive/Stage3ER2-final](../../archive/Stage3ER2-final/) | [Project history](../../README.md#final-knockout-stage) estimates about 3100 against Stockfish under roughly tournament constraints (a benchmark estimate, not a rating). On a Mac at 10 s + 0.1 s: about 2840 on Stockfish's limited-strength scale ([record](../../CLAUDE_REFINED.md)); against the v9 opponent, -264 ± 76 over 120 games, preliminary ([record](../../research/experiments/claude/REPORT.md)). The two scales disagree and are not comparable |
| Sage 2 | [`sage_epyc`](../../sage_epyc/) with the network "Net 4" | About -19 ± 13 against the v9 opponent: 1,400 games, 10 s + 0.1 s, UHO openings, AMD EPYC 9V74 ([record](../../research/experiments/claude/REPORT.md)) |
| Sage 3 | Product 1024 T13 | +22.23 [10.62, 33.89] against a 512-wide build of the time (not Sage 2 as listed here): 35 wins, 313 draws, 12 losses, 120 s + 0.5 s, 180 near-level openings, desktop Ryzen. The speed changes were only in the newer side ([record](https://github.com/NikodemSan/Sage/blob/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/product-20261219/net4-product1024-independent/REPORT.md)) |
| Sage 4 | Compact T13, commit [`001005a`](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) | +15.45 [5.79, 25.14] against Sage 3: 23/330/7, 120 s + 0.5 s, 180 fresh openings with colours reversed, desktop Ryzen ([record](../../development-log/2026-12-29-1508-utc-codex-compact-player.md)). +188 [167, 210] against v9 at 10 s + 0.1 s, UHO, Apple M5 Max ([record](../../research/experiments/claude/sage5-20261230/README.md)) |
| Sage 5 | Pawn coverage network on the shared-mask board, commit [`04c1fa4`](https://github.com/NikodemSan/Sage/tree/04c1fa4) | +29 [8, 51] against Sage 4: 287 games, 10 s + 0.1 s, UHO, M5 Max, stopped early by hand. +212 [193, 234] against v9 in the same conditions. No 120 s + 0.5 s games ([record](../../research/experiments/claude/sage5-20261230/README.md)) |
| Sage 6 | The current build | +77 [62, 92] against Sage 4: 450 games, 120 s + 0.5 s, near-level openings, rented Intel servers ([record](../../research/experiments/claude/sage6-20261231/README.md)). +295 [274, 317] against v9: 600 games, 10 s + 0.1 s, UHO ([promotion entry](../../development-log/2026-12-31-1200-utc-claude-sage6-main.md)) |

Sage 6 has not played Sage 5 directly; an earlier step of its line did
(see [Results](results.md)).
