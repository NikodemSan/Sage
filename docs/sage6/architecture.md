# Architecture

[Back to the index](README.md)

## Files in the playing package

| File | Role |
| --- | --- |
| [agent.py](../../agent.py) | Entry point `get_move`, start-up and warm-up, tablebase lookup at the root |
| [zengine.py](../../zengine.py) | Owns the memory, iterative deepening, time budget, game history, anti-repetition |
| [zsearch.py](../../zsearch.py) | The search, transposition table, move ordering, parameters |
| [zboard.py](../../zboard.py) | Board, move generation, make and unmake, attacks, hashing, the `fixed` compile helper |
| [zeval.py](../../zeval.py) | Network inputs, incremental accumulators, handmade terms |
| [zdense.py](../../zdense.py) | Network output: direct sum and second layer |
| [zpaired.py](../../zpaired.py) | Processor detection (AVX2), packing and range checks of output weights |
| [netconfig.py](../../netconfig.py) | Network shape constants and the contract string the weights must match |
| [sl_spec.py](../../sl_spec.py) | Baseline material and piece-square tables and scale constants |
| [params.json](../../params.json) | Search settings that override the defaults |
| `weights.npz` | The network |
| `syzygy/` | 35 WDL and 35 DTZ tablebase files |
| [provenance.json](../../provenance.json) | SHA-256 of every packaged file and the record of the build |

The exact list is enforced by
[testing/package_engine.py](../../testing/package_engine.py). Today it verifies
82 files, 22.7 million bytes unpacked, against a 50,000,000 byte limit.

Other folders (`archive/`, `sage_epyc/`, `sage_refined/`, `training/`,
`research/`, `analysis/`, `testing/`) are not part of the playing package.

## Data flow for one move

```mermaid
flowchart LR
    F[FEN and clock] --> A[agent.get_move]
    A -->|3 or 4 pieces| T[Syzygy probe]
    A --> B[zengine.budget]
    B --> S[Engine.search]
    S --> N[zsearch.negamax]
    N --> Q[zsearch.qsearch]
    N --> E[zeval.evaluate_net]
    Q --> E
    E --> O[zdense.output]
    N <--> TT[(Transposition table)]
    S --> M[UCI move]
```

[get_move](../../agent.py#L95) in order:

1. Build a python-chess board. Raise an error if the position is already over.
2. Below 100 ms, return the first legal move.
3. Try [tb_root_move](../../agent.py#L53).
4. Compute the soft and hard time limits from the clock and
   `board.ply()`, assuming a 500 ms increment.
5. [Engine.search](../../zengine.py#L162), check the move is legal, read the
   expected line from the hash table, record the position after the move.

Diagnostic lines (start-up time, weights hash, depth, score, nodes) go to
standard error. `ENGINE.last_info` holds the details of the last move.

## Memory layout

All search memory is one structured NumPy record, `WORK_DTYPE`, defined in
[zsearch.py](../../zsearch.py#L763). The functions receive it and take views of
the fields they need. Sizes, computed from the dtype:

| Field | Shape | Bytes | Holds |
| --- | --- | ---: | --- |
| `tt` | 2 × 2^23 int64 | 134,217,728 | Transposition table |
| `cont` | 1560 × 1560 int16 | 4,867,200 | Continuation history |
| `corrcont` | 1560 × 1560 int16 | 4,867,200 | Correction by the last two moves |
| `pawnhist` | 1024 × 1560 int16 | 3,194,880 | History per pawn structure |
| `corrnp` | 3 × 2 × 16384 int16 | 196,608 | Correction by non-pawn pieces |
| `mvbuf`, `scbuf` | 130 × 256 int32 each | 133,120 each | Moves and their ordering scores per ply |
| `corr` | 2 × 16384 int32 | 131,072 | Correction by pawn structure |
| `history` | 2 × 14400 int32 | 115,200 | From-to history |
| `caphist` | 1560 × 13 int32 | 81,120 | Capture history |
| `undo`, `hs`, `ss` | | 11,440, 8,192, 6,624 | Undo records, position hashes, per-ply search stack |
| whole record | | 147,971,128 | |

Outside the record: the network input weights (about 18.1 million bytes), and the
accumulator stack of 146 rows × 2 sides (about 1.2 million bytes).

A table index such as 1560 is 13 piece codes × 120 mailbox squares.

**Board.** A 10 × 12 [mailbox](glossary.md#mailbox) (`bd`) plus colour and
piece-type [bitboards](glossary.md#bitboard) kept inside the state array `st`
([zboard.py](../../zboard.py)). Moves are integers holding from, to, promotion
and flags.

**Transposition entry.** Two 64-bit words, 16 bytes. The first is the upper bits
of the position hash with the raw network score in the low 16 bits. The second
packs move, score, depth, bound type, search generation and a PV bit
([tt_pack](../../zsearch.py#L217), [tt_store](../../zsearch.py#L277)). The table
is asked into the processor cache as soon as a move is made
([_fetch](../../zsearch.py#L241)).

## Start-up and Numba compilation

Numba turns the Python search into machine code when the program starts. The
competition counts this against the start-up limit (30 s at the London final).

- [fixed](../../zboard.py#L55) compiles a function at once for one exact argument
  signature and then forbids any other, so nothing is compiled twice. Nothing is
  cached on disk (`cache=False`).
- The search's two recursive functions each call themselves from a single place,
  because every extra call site adds compile time.
- Before compiling, [zboard.py](../../zboard.py#L24) replaces Numba's atomic
  reference counting with plain increments. This is safe only because the engine
  is single-threaded. `SAGE_ATOMIC_REFCOUNT=1` turns the patch off.
- [agent.py](../../agent.py#L30) loads the weights, then searches three positions
  to depth 4 as a warm-up and clears what it learned.
- `params.json` and `SAGE_PARAMS` are read before compilation and become
  constants in the machine code. Changing them in a running program does nothing.
- Thread counts for OpenMP, OpenBLAS, MKL and Numba are set to 1.

Recorded timing: import and compile took 23.5 s on one AMD Zen 3 core against
the 30 s limit ([record](../../research/experiments/claude/sage6-20261231/README.md),
for a build differing from this one only in `params.json`). **It has not been
timed on the competition's EPYC 9V74.**

## Processor paths

The integer results are meant to be identical on every path; only speed differs.

| Where | Path | Chosen when |
| --- | --- | --- |
| Output layer | AVX2 | x86 with AVX2 ([zpaired.py](../../zpaired.py#L12)) |
| Second-layer products | VNNI (`vpdpbusd`) | AVX2 plus AVX-512 VNNI and VL; `SAGE_VNNI=0` disables ([zdense.py](../../zdense.py#L23)) |
| Second-layer products | ARM `sdot` | 64-bit ARM with the dot-product instruction, including Apple M chips |
| Output layer | generic vector code | Neither of the above |
| Output layer | plain scalar loop, [reference](../../zdense.py#L249) | Only with `SAGE_PLAIN=1`. Slow; for checks |
| Accumulator updates | generic vector code, 16 × int16 | All processors; Numba's compiler picks the instructions ([zeval.py](../../zeval.py#L323)) |

Setting `NUMBA_CPU_NAME` or `NUMBA_CPU_FEATURES` turns the AVX2 and ARM
special paths off.

The record states that a 64-bit ARM Mac and an x86 server with AVX2 and VNNI
gave the same moves, scores and node counts on the 24 check positions.

## Limits

| Limit | Value | Where |
| --- | --- | --- |
| Threads | 1 | [agent.py](../../agent.py) |
| Search depth | 64 iterations | `max_depth` in [search](../../zengine.py#L162) |
| Ply from the root | the evaluation is returned at ply 120; arrays allow 128 | `MAX_PLY` |
| Game history | last 600 positions | [set_position](../../zengine.py#L99) |
| Hash table | 2^23 entries, fixed at compile time | `TT_BITS` |
| Tablebase pieces | 4, at the root only | `TB_MAX_PIECES` |
| Score range of the evaluation | -20000 to 20000 | [evaluate_net](../../zeval.py#L740) |
| Mate score | 30000, "mate" above 29000 | `MATE`, `MATE_BOUND` |

Known gaps:

- The tablebase and low-clock returns in `get_move` leave before the position is
  added to the game history, so later repetition detection can miss it.
- The engine expects one game per process. Nothing detects a new game; a local
  adapter must call `ENGINE.new_game()`.
- There is no [pondering](glossary.md#pondering).
