# Sage

Sage is a chess engine written in Python, with the fast parts compiled by Numba. We built it for the AI Chessathon, under the contest's limits of one CPU core, a 50 MB package and a network we trained ourselves, and we have kept working on it since. The root of `main` runs **Sage 6**.

<!-- Event photo goes here. -->

**Contents:** [Results](#results) · [A game](#a-game) · [Run it](#run-it) · [Documentation](#documentation) · [How Sage developed](#how-sage-developed) ([first submission](#the-first-submission), [Fable](#fable), [Parable](#parable), [the fresh start](#sage---the-fresh-start), [breakthrough](#the-sage-breakthrough), [the contest](#qualification-build), [lessons](#what-the-project-taught-us), [Sage 2](#sage-2), [3](#sage-3), [4](#sage-4), [5](#sage-5), [6](#sage-6)) · [Credits](#credits-and-sources)

## Results

| Result | Conditions |
| --- | --- |
| **+77 Elo** over Sage 4, the previous `main` (95% range 62 to 92): 100 wins, 348 draws, 2 losses | 450 games, 120 s + 0.5 s, near-level openings, one thread, rented Intel servers ([record](research/experiments/claude/sage6-20261231/README.md)) |
| **+295 Elo** over the "v9" bot of the team that finished joint 2nd (274 to 317): 423 wins, 168 draws, 9 losses | 600 games, 10 s + 0.1 s, unbalanced openings, which widen gaps ([record](development-log/2026-12-31-1200-utc-claude-sage6-main.md)) |
| About 2.6 times as many positions per second as v9 | Inside that 600-game match, as logged on the [live progress page](https://claude.ai/artifact/WdamNtBPHei4xCmuh5oxoE) |
| 22.7 MB package, 82 files, unpacked | Contest limit 50 MB |

Sage 6 has not been run on the contest's own processor (AMD EPYC 9V74), where startup time and speed may differ.

## A game

<p align="center">
<img src="docs/games/sage6-vs-sage4.gif" width="440" alt="Animated board: Sage 6, playing White, beats Sage 4 in 47 moves, giving up material around moves 10 to 16.">
</p>

**Sage 6 (White) against Sage 4, 120 s + 0.5 s per side, 1-0.** One of the 100 wins in the match above, from one of its near-level openings. Sage 6 gives up the exchange with 10.Rxf6 and then a knight with 16.Nd7, and the queen comes in. After 47 moves the game was adjudicated a win under the match's rule for hopeless positions. [PGN, with each engine's evaluation, depth and time per move](docs/games/sage6-vs-sage4.pgn).

## Run it

You need Python 3.12 or later.

```sh
git clone https://github.com/NikodemSan/Sage.git
cd Sage
pip install numpy numba python-chess
python -B
```

```python
import agent
fen = "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2"
print(agent.get_move(fen, 60_000))  # 60 seconds left on the clock
```

The public entry point is `agent.get_move(fen, time_left_ms)`. Importing compiles the engine, so it takes some seconds. For a clean playing package, and to check the search, run these from the repository root:

```sh
python -B testing/package_engine.py --zip Sage.zip
python -B testing/check_sage6.py
```

The ZIP builder needs only Python 3.12 or later. The search check also uses NumPy, Numba with its llvmlite dependency, and python-chess. The generated ZIP contains the source, weights, small endgame tables and [file hashes](provenance.json). The full repository includes the research archive and exceeds the tournament size limit. The [previous player's verified versions](testing/product1024-compact-verification.json) are kept for reference.

## Documentation

[**docs/sage6/**](docs/sage6/README.md) explains the current engine: [how it thinks](docs/sage6/how-it-thinks.md) for chess players, then [architecture](docs/sage6/architecture.md), [search](docs/sage6/search.md), [evaluation](docs/sage6/evaluation.md), [settings](docs/sage6/settings.md), [testing](docs/sage6/testing.md), [results](docs/sage6/results.md) and [contributing](docs/sage6/contributing.md). The [research index](research/README.md), [development log](development-log/README.md), [project context](CONTEXT.md) and [contest rules](research/competition/rules.md) are alongside.

## How Sage developed

The first part of this story, up to [Final architecture](#final-architecture), was written after the September contest and is kept as it was. "Now", "current" and "final" in it refer to that time. The [September competition submission](archive/Stage3ER2-final/) is preserved.

Sage is a Python/Numba chess engine built for the AI Chessathon. This repository contains the final competition engine, along with most of the models and larger experiments we made during the hackathon.

<!-- Event photo of the contest goes here. -->

This project did not start on GitHub. Most of it was developed locally, usually as folders and frozen `.zip` submissions, so the Git history here does not match the real development timeline. I have tried to reconstruct that timeline below from the builds, hashes, benchmarks and match results we kept - which is why this has taken me so long.

<!-- Event photo (the old LinkedIn link expired): https://media.licdn.com/dms/image/v2/D4E22AQGKHUN6LfkWew/feedshare-shrink_1280/B4EaCsIj4SH8AQ-/0/1789594320649?e=1798675200&v=beta&t=8mYSo1GdmmqC3PmDRXorQb43DKeocgH_9ZWXGhS4bGs -->
<!-- Event photo (the old LinkedIn link expired): https://media.licdn.com/dms/image/v2/D4E22AQF5mtO_XBVLwA/feedshare-shrink_1280/B4EaCsIj6EIgAM-/0/1789594320905?e=1798675200&v=beta&t=CaA0fuRLhz9qhxgXNgAseTOQuhrChF9zKx740tzPqug -->

---

### The first submission

The oldest engine I still have is just called `submission.zip`. It was already using an NNUE-style evaluator with incremental accumulators, and the search had most of the things you would expect from a proper engine: iterative deepening, PVS / alpha-beta, a transposition table, null move, LMR, killers, history, quiescence search and Zobrist hashing.

The evaluator was a large king-relative HalfKP network:

```text
40,960 HalfKP features
          ↓
256 accumulator per perspective
          ↓
clipped activation
          ↓
512 combined values
          ↓
1
```

A lot of the code was written around the fact that Python itself was too slow for the hot path. The board/search/eval code therefore leaned heavily on Numba. That general setup stayed with the project even when the network architecture changed several times.

---

### Fable

Fable was the first big change in direction. It used a much smaller evaluator based on normal piece-square inputs rather than the huge king-relative feature space:

```text
768 piece-square inputs
       ↓
256 accumulator per perspective
       ↓
SCReLU
       ↓
512 combined activations
       ↓
1
```

The NN output was blended with a normal tapered material / PSQT evaluation, so Fable was more of a hybrid engine. We made several Fable versions after that. Some tried better draw handling, SEE, capture history, bigger TTs, Syzygy, opening books and other search changes.

I do not think the individual Fable versions are that important to the final story. What mattered was that Fable was cheap to evaluate and could search quickly. It gave us a useful reference point later, especially when Parable became much more expensive per node.

---

### Parable

Parable went back in the other direction. We built a much larger NNUE with mirrored king-relative HalfKP features and two extra hidden layers:

```text
20,480 mirrored HalfKP inputs
          ↓
         256
          ↓
          32
          ↓
          32
          ↓
           1
```

It was around 5.26 million parameters. We trained and tuned several Parable versions and changed the search around it, but the network shape stayed broadly the same.

Parable got better over time, but it was expensive. The engine was spending a lot more time evaluating each node, and the extra network capacity was not making up for the loss in search speed. That became hard to ignore when we compared it with smaller engines such as Fable.

Eventually we stopped trying to keep improving that architecture and started again with Sage.

---

### Sage - the fresh start

Sage was the rebuild. Instead of using a separate king bucket for every king square, it used eight coarse king regions. That cut the sparse feature count down to 6,144. We also removed Parable's two 32-wide hidden layers.

The Sage network was:

```text
6,144 king-bucketed inputs
          ↓
256 accumulator per perspective
          ↓
SCReLU
          ↓
512 combined activations
          ↓
1 of 8 piece-count output heads
          ↓
1
```

Sage also used a fixed material / PST evaluation underneath the network. The NN was trained as a residual on top of that baseline instead of being responsible for the whole evaluation by itself.

The network ended up at roughly 1.58 million parameters. We had 50M and 150M training versions, but they were the same basic architecture. The 150M weights became the ones we kept using for almost all of the later work as the model we trained on 339M ended up performing worse.

---

### The Sage breakthrough

Once the 150M network was in place, we mostly stopped changing the NN and started spending our time on search.

There were a lot of branches. Stage 2C was a refactor that looked fine logically but was much slower in practice, so it was dropped. Stage 4 tried to make repetition and fifty-move handling more correct, but the history-aware TT checks cost too much search speed. Stage 5 and Stage 6 kept working on the TT/context problem and memory layout. Stage 7D added continuation-history style ordering.

The version that kept standing out was Stage 3. It used the same 150M network, searched about 7% faster than the earlier Sage search in our tests, and did not show a strength loss in the match testing we ran. After trying several newer branches, we kept ending up back at Stage 3 because it was fast and reliable. This was a big takeaways as stage 3 simply did less expensive bookkeeping in the hot path while keeping the mature search heuristics that already worked, so, moving forward we focused on simplicity and speed.

---

### Endgame conversion

The next problem was not really search speed. It was converting positions that Sage already knew were winning.

In some low-material games the eval could be huge, but the engine would still shuffle around, make very slow progress, or let the fifty-move counter get uncomfortably high. Stage 8E added a small mop-up term for obvious winning endings, especially positions where one side was basically down to a bare king. There was a game in the tournament where we kept a king in check for over 100 moves while being up a queen.

The bonus pushed the losing king toward the edge and encouraged the winning king to get closer. It was intentionally narrow rather than a replacement endgame evaluator.

Stage 8F tried something different: giving progress moves such as pawn pushes more preference at the root when the fifty-move clock was getting high. That could change the search effort, but it did not reliably make Sage choose the move we actually wanted.

So instead of keeping the whole Stage 7/8 search line, we copied the useful Stage 8E mop-up idea back onto Stage 3. That became Stage 3E.

---

### Anti-repetition

Even with better endgame evaluation, Sage could still repeat in positions where it was clearly ahead.

We did not want to make repetition illegal or always bad. If the engine is worse, repeating can obviously be the right move. The eventual ER2 / R2 solution only does anything after the normal Stage 3E search is finished.

If the chosen root move goes back to a recent reversible position, Sage is already clearly ahead, the search completed deeply enough, and there is another legal move available, the engine runs a small extra search without the repeating root moves. It only switches moves if that second search still says the fresh move is clearly winning.

So normal search still decides the move first. The anti-repeat code is more of a last check for obvious winning-position loops.

---

### Qualification build

By the time we were preparing the qualification build, the engine had more or less settled into:

```text
Stage 3 search
+
Sage 150M NNUE
+
endgame mop-up
+
anti-repetition protection
```

A lot of newer experiments existed by then, but we did not just use the newest branch. Stage 3 was still the search we trusted most, and the useful later changes were added back onto it.

We ended the qualification stage in **49th place**, only just above the cutoff for the final. Qualification came down to the last game, so we made it through about as narrowly as possible.

---

### Finals: R2

Once we had qualified, we kept working on the same basic engine rather than starting another architecture. R2 / Stage3ER2 was:

```text
Stage 3 search
+
Sage150 NNUE
+
Stage 8E-derived mop-up
+
ER2 root-only anti-repeat rescue
```

In our R2 vs Stage 3E match:

```text
20 pairs / 40 games
R2:
8 wins
28 draws
4 losses
Score: 55%
```

The anti-repeat code only triggered occasionally and used a tiny fraction of the total search time, which was what we wanted. It was there to catch a specific failure mode rather than reshape the whole search.

There was also a new constraint for the final that we had not been designing around during qualification: the engine now had to initialise within **30 seconds rather than 90 seconds**. We were already close to that limit in our own testing at around 28 seconds, so it was not a complete redesign, but there was not much safety margin either.

---

### Final Sage build

The final submitted Sage was still based on Stage3ER2 and used the same Sage150 NNUE. Most of the last work was on startup time, search behaviour and a few endgame edge cases.

The biggest final-specific engineering job was making startup comfortably fit the new 30-second limit. We changed the Numba setup so the hot functions had **one pinned signature** instead of being allowed to compile extra specialisations, added a best-effort **on-disk Numba cache**, and changed a couple of recursive boolean arguments so Numba would not create separate `Literal[True]` / `Literal[False]` versions of the search. We also removed some dead staged-TT ordering code that was still costing compile time. The archived final build records a cold initialisation time of roughly **17 seconds** after these changes, with a much faster startup when the cache was reusable.

The final build also made a few playing-strength changes rather than being purely an initialisation patch. Repetitions created only inside the current search tree were treated as draws, while actual game-history repetitions still followed the proper threefold logic. The transposition table was increased, and we made some smaller pruning and time-management changes that had survived the final-day guard matches.

There was also more endgame work. The mop-up code was extended to handle **two bishops vs king**, and we experimented with **bishop + knight vs king**. The two-bishop case worked well; the bishop-and-knight logic had the right corner-colour idea but still did not execute the mate reliably at normal game depth, so I would not describe that ending as solved.

The final engine was still recognisably the same Sage we had qualified with: the same Sage150 NNUE and the same Stage 3 lineage, but with the endgame and repetition work tightened up and the runtime made much safer for the final environment.

---

### Final knockout stage

In the knockout stage we won our **round-of-64 match 3–1**. In the round of 32 we were then matched against the bot that went on to win the competition, and lost **4–0**.

That result was a little frustrating in hindsight because Sage had improved a lot between qualification and the final. Afterwards, when we tested the qualification build and the final build against Stockfish under roughly the same constraints as the tournament, the qualification engine came out at around **2900 Elo** and the final Sage at around **3100 Elo**. These were benchmark estimates rather than official ratings, but they suggested that the final engine was a few hundred Elo stronger.

Because we had only just qualified in 49th, we ended up with one of the hardest possible round-of-32 pairings just after making one of the biggest strength jumps of the project. The final result therefore did not really show how much stronger Sage had become since the qualification stage.

---

### What the project taught us

The biggest thing we changed our minds about was network size. Early on, making the NN stronger mostly meant making it bigger. Parable pushed that quite far. In the end, Sage worked better for us because it was much cheaper and gave the search more time.

We also had plenty of changes that looked good in isolation and then did not survive testing. Some lost too much NPS. Some used more memory. Some were more correct but made the engine weaker under the actual clock. Some just did not change the match results enough to be worth keeping.

By the end we were fairly conservative about promoting changes. We normally wanted a correctness check, a fixed-depth comparison, performance numbers and games before replacing the current build.

That is why the final Sage still contains a fairly old search core. Stage 3 kept winning its place back. The later additions were mostly small fixes for problems we had actually seen in games rather than a full rewrite every time.

---

### Final architecture

The final Sage evaluator was still the same basic architecture introduced with the Sage reset:

```text
6,144 sparse king-bucketed features
              ↓
256 accumulator per perspective
              ↓
SCReLU
              ↓
512 combined values
              ↓
1 of 8 piece-count bucketed linear heads
              ↓
learned residual score
              +
fixed material / PST baseline
              +
narrow endgame mop-up terms
```

Compactly:

```text
6144 → 256×2 → SCReLU → 512 → bucketed linear → 1
```

---

*The text written after the September contest ends here.*

### After the contest

The chapters below are taken from the repository's records. Elo figures come from separate matches with different opponents, openings, clocks and machines, so do not add them together.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assets/strength-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assets/strength-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/strength-dark.svg">
  <img src="docs/assets/strength-light.svg" width="100%" alt="Elo against the v9 bot at 10 s + 0.1 s: Sage 1 -264 (preliminary), Sage 2 -19, Sage 4 +188, Sage 5 +212, Sage 6 +295.">
</picture>

*Elo against the same opponent, the v9 bot, at 10 s + 0.1 s with unbalanced openings. Bars are 95% ranges and n is the number of games. Open circles (Sage 1, preliminary, on a busy Mac; Sage 2, on an AMD EPYC 9V74) used earlier setups than the filled ones, so read that gap loosely. Sage 1 is the September submission. Sage 3 did not play v9.*

### Sage 2

Sage 2 is [`sage_epyc`](sage_epyc/): a rewritten search, speed fixes for the contest's EPYC processor, and a network called Net 4. The network kept the 6,144 → 256 per side shape. It was continued from the team's own earlier weights on Stockfish self-play positions and the public Lichess evaluation database.

Against v9 it measured about -19 ± 13 Elo over 1,400 games at 10 s + 0.1 s on an AMD EPYC 9V74. It never replaced the root player, and it remains the pin both of us compare against. [Report](research/experiments/claude/REPORT.md)

### Sage 3

Sage 3, also called Product 1024 T13, widened the network to 1,024 per side, multiplied the two halves together, and was trained from scratch on about 812 million positions per pass for four passes. T13 is the research records' label for a set of speed changes.

It became the root player on 21 December. Against a 512-wide build of the time (not Sage 2) it scored 35 wins, 313 draws and 12 losses, +22.23 Elo (10.62 to 33.89), at 120 s + 0.5 s from 180 near-level openings on a desktop Ryzen. The speed changes were only in the newer side. [Record](https://github.com/NikodemSan/Sage/blob/4a8b1e1e17ca2483b1702ba55b875f516ff477d9/research/experiments/codex/product-20261219/net4-product1024-independent/REPORT.md)

### Sage 4

Sage 4 kept the network and made the code around it leaner: a compact search state and packed integer arithmetic.

It became the root player on 29 December. Against Sage 3 it scored 23 wins, 330 draws and 7 losses, +15.45 Elo (5.79 to 25.14), at 120 s + 0.5 s on a desktop Ryzen. [Record](development-log/2026-12-29-1508-utc-codex-compact-player.md). Later, against v9, it scored +188 (167 to 210) over 600 games at 10 s + 0.1 s. [Commit `001005a`](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e)

### Sage 5

Sage 5 added inputs that show the network which pieces pawns protect or attack, and moved to a quicker board.

It was a candidate only. It scored +29 Elo (8 to 51) against Sage 4 over 287 games at 10 s + 0.1 s from unbalanced openings, stopped early by hand, and +212 (193 to 234) against v9. It played no games at the contest's clock. [Record](research/experiments/claude/sage5-20261230/README.md) · [Commit `04c1fa4`](https://github.com/NikodemSan/Sage/tree/04c1fa4)

### Sage 6

Sage 6 has a longer-trained network, on 4.5 billion positions, that sees which pieces are attacked and defended. It also uses the clock better, has four search additions and was retuned by self-play.

It became the root player on 31 December. At 120 s + 0.5 s from near-level openings it beat Sage 4 by +77 Elo (62 to 92) over 450 games. The aim had been +100: an earlier build of the same line reached +116 on unbalanced openings, but level openings are closer to the contest. [Full record, checks and rejected ideas](research/experiments/claude/sage6-20261231/README.md) · [Promotion](development-log/2026-12-31-1200-utc-claude-sage6-main.md)

## Credits and sources

Built by Nikodem and Zain, with Claude and Codex as engineering agents. These public projects made it possible.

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
