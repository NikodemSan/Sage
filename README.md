<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/hero-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/hero-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg">
  <img src="docs/assets/hero-light.svg" width="100%" alt="Sage, a chess engine written in Python. Written in Python, plays like it isn't. +77 Elo over Sage 4 in 450 games at 120 s + 0.5 s from near-level openings, 95% interval 62 to 92.">
</picture>
</p>

<p align="center">
<b><a href="#play-it">Play it</a></b> &nbsp;·&nbsp;
<b><a href="docs/sage6/README.md">Read the docs</a></b> &nbsp;·&nbsp;
<b><a href="docs/sage6/results.md">Check the results</a></b> &nbsp;·&nbsp;
<b><a href="https://claude.ai/artifact/WdamNtBPHei4xCmuh5oxoE">Follow the build live</a></b>
</p>

**A chess engine you can actually read.** Sage is Python, made fast by Numba. It runs on one core and ships in a package well under 50 MB. It started as our entry for the AI Chessathon, where it finished 49th. Then we kept going.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/stats-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/stats-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/stats-dark.svg">
  <img src="docs/assets/stats-light.svg" width="100%" alt="+77 Elo over Sage 4 (450 games, 120 s + 0.5 s, near-level openings, 95% 62 to 92). +295 Elo over the joint 2nd team's contest bot (600 games, 10 s + 0.1 s, unbalanced openings, 274 to 317). About 2.6 times that bot's positions per second. 2 losses in 450 games against Sage 4.">
</picture>

<sub>The fine print: +77 Elo [62, 92] is 100 wins, 348 draws and 2 losses against Sage 4, one thread each, on rented Intel servers, from near-level openings with colours reversed (<a href="research/experiments/claude/sage6-20261231/README.md">record</a>). +295 [274, 317] is 423 wins, 168 draws and 9 losses in fast games from unbalanced openings, which widen gaps (<a href="development-log/2026-12-31-1200-utc-claude-sage6-main.md">record</a>); the rival is the "v9" bot of the team that finished joint 2nd in the contest. 2.6× is about 1.48 million against 0.57 million positions per second inside that match, as logged on the <a href="https://claude.ai/artifact/WdamNtBPHei4xCmuh5oxoE">live page</a>. <b>Sage 6 has not been run on the contest's own processor.</b></sub>

## From underdog to +295

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/climb-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/climb-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/climb-dark.svg">
  <img src="docs/assets/climb-light.svg" width="100%" alt="Elo against the same rival at 10 s + 0.1 s: Sage 1 -264 (preliminary), Sage 2 -19, Sage 4 +188, Sage 5 +212, Sage 6 +295.">
</picture>

Sage 1 lost to that rival. Sage 6 lost 9 games out of 600 to it.

<sub>Each point is its own match against the same opponent, so nothing is added up. Sage 1 ran on a busy Mac and Sage 2 on an AMD EPYC 9V74, both with earlier setups; see the <a href="docs/sage6/README.md#version-history">version history</a> for the conditions of each. Sage 3 has not played this rival.</sub>

## How it thinks, in 4 pictures

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/think-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/think-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/think-dark.svg">
  <img src="docs/assets/think-light.svg" width="100%" alt="Look: a position and a clock go in. Search: moves, replies, and replies to those. Judge: a neural network scores where each line ends. Move: one move comes out.">
</picture>

Want the whole story of one real move? [How Sage thinks](docs/sage6/how-it-thinks.md) needs no programming knowledge.

## Why it's different

- **Pure Python plus Numba.** The board, the search and the network are all Python you can read, compiled to machine code at start-up.
- **One core.** No thread army. Speed has to be earned.
- **Under 50 MB.** The whole playing package is 82 files and 22.7 MB unpacked, endgame tables included.
- **A brain we trained from scratch.** No published chess network inside. Sage 6's learned from 4.5 billion positions and sees which pieces are attacked and defended.

New in Sage 6: that longer-trained network, better use of the clock, four search additions and retuned settings. [Full record, checks and rejected ideas](research/experiments/claude/sage6-20261231/README.md) · [Promotion](development-log/2026-12-31-1200-utc-claude-sage6-main.md)

## Play it

The root of `main` runs **Sage 6**. You need Python 3.12 or later.

```sh
git clone https://github.com/NikodemSan/Sage.git
cd Sage
pip install numpy numba python-chess
python -B
```

Then ask it for a move:

```python
import agent
fen = "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2"
print(agent.get_move(fen, 60_000))  # 60 seconds left on the clock
```

Importing compiles the engine, so give it some seconds. The public entry point is `agent.get_move(fen, time_left_ms)`: a position and your remaining milliseconds in, one UCI move out.

For a clean playing package, and to check the search, run these from the repository root:

```sh
python -B testing/package_engine.py --zip Sage.zip
python -B testing/check_sage6.py
```

The ZIP builder needs only Python. The search check also uses NumPy, Numba with its llvmlite dependency, and python-chess. The ZIP holds the source, weights, small endgame tables and [file hashes](provenance.json). The full repository includes the research archive and exceeds the contest's size limit.

## Go deeper

| If you want | Read |
| --- | --- |
| The guided tour | [Sage 6 documentation](docs/sage6/README.md) |
| The engine room | [Architecture](docs/sage6/architecture.md) · [Search](docs/sage6/search.md) · [Evaluation](docs/sage6/evaluation.md) · [Settings](docs/sage6/settings.md) · [Time management](docs/sage6/time-management.md) |
| The evidence | [Results](docs/sage6/results.md) · [Testing](docs/sage6/testing.md) · [Training](docs/sage6/training.md) · [Research index](research/README.md) · [Development log](development-log/README.md) |
| To change something | [Contributing](docs/sage6/contributing.md) · [Project context](CONTEXT.md) · [Glossary](docs/sage6/glossary.md) |
| The rules it plays by | [Contest rules](research/competition/rules.md): 120 s + 0.5 s, one AMD EPYC 9V74 core, 2 GB of memory, 30 s to start, 50 MB |

## The line-up

| Version | What changed | Where |
| --- | --- | --- |
| **Sage 6** | Longer-trained network, retuned search | the root of `main` |
| Sage 5 | Network that sees pawn coverage | [`04c1fa4`](https://github.com/NikodemSan/Sage/tree/04c1fa4) |
| Sage 4 | Same brain as Sage 3, faster | [`001005a`](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) · [verified versions](testing/product1024-compact-verification.json) |
| Sage 3 | A four times wider network | [record](https://github.com/NikodemSan/Sage/blob/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/product-20261219/net4-product1024-independent/REPORT.md) |
| Sage 2 | Rewritten search, "Net 4" | [`sage_epyc`](sage_epyc/) |
| Sage 1 | The September contest build | [preserved submission](archive/Stage3ER2-final/) |

## The story so far

We entered the AI Chessathon, scraped into the final in 49th place, won our round-of-64 match 3–1, then ran into the eventual champion and lost 4–0. Several engines, a lot of dead ends and one stubborn search core led to the Sage you see here. Most of that happened before this repository, and we reconstructed it: **[read the project history](docs/history.md)**.

## Credits and sources

Built by Nikodem and Zain, with Claude and Codex as engineering agents. The network is our own. These public projects made it possible.

| Source | What we took from it |
| --- | --- |
| [Stockfish public training positions](https://huggingface.co/datasets/official-stockfish/master-binpacks) | Positions marked by Stockfish, used to train our network. By the Stockfish contributors, ODbL licence |
| [Stockfish network trainer](https://github.com/official-stockfish/nnue-pytorch) and [its NNUE guide](https://official-stockfish.github.io/docs/nnue-pytorch-wiki/docs/nnue.html) | How a network is built and trained, and the data reader |
| [Lichess evaluation database](https://database.lichess.org/#evals) | Training positions (CC0) for the earlier Sage 2 networks |
| [Fishtest](https://tests.stockfishchess.org) · [fastchess](https://github.com/Disservin/fastchess) · [UHO opening books](https://github.com/official-stockfish/books) | The testing method, the match runner and the fast-test openings |
| [Numba](https://numba.pydata.org) · [NumPy](https://numpy.org) · [python-chess](https://github.com/niklasf/python-chess) | Speed, arrays, and the rules of chess at the front door |
| [Syzygy tablebases](https://github.com/syzygy1/tb) | Endgame data by Ronald de Man, so tiny endings are played exactly |
| [Chess Programming Wiki](https://www.chessprogramming.org) | The reference for how engines search and judge |
| [Alexandria](https://github.com/PGG106/Alexandria) · [Berserk](https://github.com/jhonnold/berserk) · [Bullet](https://github.com/jw1912/bullet) | Published notes that gave us ideas |
| [London v9](https://github.com/TahaKhanM/AIChessathon-onsite) | The sparring partner. Used only as an opponent, never copied into Sage |

No Stockfish or other third-party engine code plays inside Sage.
