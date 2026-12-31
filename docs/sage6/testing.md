# Testing

[Back to the index](README.md) · [Results](results.md)

Run commands from the repository root. You need Python 3.12; the check also needs
NumPy, Numba (with llvmlite) and python-chess. The record's matches used Python
3.12.3, Numba 0.62.1 and NumPy 2.2.6.

## 1. The build check

```sh
python -B testing/check_sage6.py
```

It clears `SAGE_*` and `NUMBA_*` variables, imports the engine, and verifies:

- the weights shape, the 128 MiB hash table, the tablebases, and that every value
  in `params.json` reached the search;
- the SHA-256 of every packaged file against `provenance.json`;
- 24 stored game histories searched to depth 12: every iteration's move, score
  and node count must match [sage6-fixtures.json](../../testing/sage6-fixtures.json)
  (1,036,367 nodes in total);
- one timed public call and one tablebase call.

It prints one JSON line. On the documentation author's Mac it passed with 24
histories and 1,036,367 nodes. It takes well under a minute.

It proves the build behaves like the recorded one. It does **not** measure
strength. Any intended change to search or evaluation makes it fail until the
traces and hashes are updated ([Contributing](contributing.md#what-to-run)).

`check_product1024.py` and `check_sage5.py` were written for earlier builds.

## 2. Packaging

```sh
python -B testing/package_engine.py                  # verify only
python -B testing/package_engine.py --zip Sage.zip   # also write the ZIP
```

It checks the file list, every hash and the 50,000,000 byte limit, and never
overwrites an existing ZIP. Today: 82 files, 22,671,658 bytes unpacked. (The
Sage 6 record gives 22,671,659; `provenance.json`, which is counted, was edited
at promotion.)

## 3. Running a fair match

Matches use many processor cores for hours. They are **not** light work, and the
commands in this section were not run while writing these pages.

Not in the repository, and required: the
[fastchess](https://github.com/Disservin/fastchess) match runner, and for the
unbalanced book the file `UHO_Lichess_4852_v1.epd`. The level openings are
included: [level.epd](../../research/experiments/claude/sage6-20261231/tools/level.epd).

**Players.** Each engine is a folder holding a complete package. Get the previous
player with:

```sh
git worktree add ../sage4 001005a
```

**UCI adapter.** [testing/sage_py_uci.py](../../testing/sage_py_uci.py) lets a
match runner talk to `get_move`. It passes the match's real increment to the time
budget (unless `SAGE_REAL_INC=0`) and by default compiles from a fresh Numba cache.
[testing/sage_py.sh](../../testing/sage_py.sh) has one computer's Python path
written in; adjust it or call Python directly.

**Match at the competition clock from level openings** (the settings in the
record; `-concurrency` must leave a physical core free per game):

```sh
fastchess \
  -engine name=new cmd=python3 args="$PWD/testing/sage_py_uci.py $PWD" proto=uci \
  -engine name=base cmd=python3 args="$PWD/testing/sage_py_uci.py $PWD/../sage4" proto=uci \
  -each tc=120+0.5 -rounds 500 -games 2 -repeat -concurrency 8 \
  -openings file=research/experiments/claude/sage6-20261231/tools/level.epd format=epd order=random \
  -resign movecount=5 score=800 -draw movenumber=40 movecount=8 score=10 -maxmoves 200 \
  -startup-ms 120000 -pgnout file=games.pgn
```

[testing/match.py](../../testing/match.py) is a shorter way for UHO screens. It
expects `testing/fastchess` and `testing/books/`, neither committed. Its two
engines are named after their folders, so give the folders different names:

```sh
python -B testing/match.py sage sage:../sage4 --tc 10+0.1 --games 400 -c 8
```

**Fair-match checklist**

- Same opening played twice with colours swapped (`-games 2 -repeat`).
- One thread and the same hash size per engine; one physical core per game.
- Same machine for both, and no other heavy work.
- Choose the openings, clock and stopping rule **before** starting.
- Check for crashes, illegal moves and time losses before reading the score.
- Keep the PGN files and write down the source commit and weights hash.

## Reading the numbers

**Elo** turns a score into a rating difference:
`Elo = -400 × log10(1 / score - 1)`, where a win is 1 and a draw 0.5.
50% is 0; 61% is about +78.

**The range.** "+77, 62 to 92" means the data are consistent, at 95% confidence,
with a true difference between about 62 and 92 *in those conditions*. A range that
includes 0 means the test did not show a difference either way. It does not cover
different openings, clocks, machines or opponents.

**Paired ranges** treat the two colour-swapped games as one result. That removes
much of the luck of a lopsided opening. `match.py` prints a simpler per-game
error; use [score.py](../../research/experiments/claude/sage6-20261231/tools/score.py)
for paired ranges.

**Draws.** At a long clock from level positions most games are drawn (348 of 450
for Sage 6). Draws are real information: they narrow the range and pull Elo
toward 0.

**Level versus unbalanced openings.** An unbalanced book (UHO) gives one side an
edge, so there are fewer draws and the same difference in strength appears as a
larger Elo. Sage 6's line shows +116 on UHO and +77 (a later, stronger step) on
level openings. Contest games start close to level, so quote the level figure.

**Stopping early.** A match stopped when the result looks good overstates the
gain somewhat. Matches stopped by hand did not reach a planned length; say so.

**Do not add Elo** from different tests: gains overlap, and conditions differ.

## Reproducing the published scores

```sh
python -B research/experiments/claude/sage6-20261231/tools/score.py \
  research/experiments/claude/sage6-20261231/games/*.gz
```

This prints one line per saved PGN file (eight files). All eight agree with the
matching rows of
[results.jsonl](../../research/experiments/claude/sage6-20261231/results.jsonl),
which was checked while writing these pages. Other rows of that file have no PGN
in the folder, so they can only be re-added from their pair counts, not replayed.

## Tuning

[testing/spsa.py](../../testing/spsa.py) is an SPSA tuner that drives fastchess.
It needs many games; the second Sage 6 round used 7,500 at 4 s + 0.04 s.
