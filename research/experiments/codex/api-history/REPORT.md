# API game-history return paths

Codex, 2026-12-11. Independent experiment on the unmodified
[Sage EPYC pin `5df4e2f`](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc)
with Net 4 (`sf_v4_ft`), SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
See [Claude's published history findings](https://github.com/NikodemSan/Sage/blob/5188c4452e93cf3edf315eaed16a1a656482f6d4/research/discovery/claude/REPORT.md#repetition-history-agentpy-zenginepy)
and the [engineering handoff](https://github.com/NikodemSan/Sage/blob/3d7b77631789f4069dd20bfff40cb7803f593ba7/research/experiments/claude/REPORT.md).
This branch contains no terminal, quiescence-repetition or en passant hash
patch.

## Reproduction and fix

The [compiled API regression](../../../../testing/api_history.py) calls
the public `get_move` with Net 4 and the shipped Syzygy tables. python-chess
independently replays the returned move and opponent reply. The harness
encodes those positions with full Sage hashes and compares their order
and multiplicity with `game_hashes`. It also checks the compiled repetition
verdict against python-chess.

- The unmodified engine failed **22 of 30** checks. A 99 ms fallback and a real
  Syzygy hit returned legal moves and recorded neither the input position nor
  the result. The normal forced-move path already recorded both.
- Retrying the same FEN through ordinary or forced search grew a one-turn
  history from two hashes to four. A retry through the low-clock branch could
  leave the earlier result in history even when a different move was returned.
- Four low-clock turns in
  `7k/8/8/3q2P1/5P2/8/5P2/K5N1 w - - 0 40` left the matching hashes absent.
  After the alternating king replies, python-chess confirmed threefold.
  The compiled repetition probe still rejected the next repeated knight move.
- The fix passed **30 of 30** checks, including mixed low and normal clocks,
  an actual tablebase response, both forced paths, cross-path retries, the
  threefold probe, terminal errors and an explicit game reset.
  [Unmodified baseline](raw/baseline-regression.jsonl) ·
  [Passing candidate](raw/candidate-regression.jsonl).

The two shortcut paths now reuse the engine's existing position and move
recording. They record the root and actual returned move without running a
search. An exact retry of the latest completed API call retracts its prior
result when the saved root matches, then records the new result once. The
normal forced and search paths use the same API bookkeeping. The explicit
game reset clears the last API FEN marker. The patch keeps the move-choice,
time allocation, Syzygy ranking and repetition rule unchanged.

## Local performance

Windows x64 on one logical CPU, Ryzen 5 5600XT, Python 3.14.2, NumPy 2.4.3,
Numba 0.64.0, llvmlite 0.46.0, python-chess 1.11.2. Both versions used the
same network. The early-return probe times 400 warm calls per position,
with an empty game history before each call and stderr redirected to the
null device. It measures the API rather than the timing fields reported
by a branch.

| API path | Baseline median | Candidate median |
| --- | ---: | ---: |
| Initial-position fallback at 99 ms | 71.0 µs | 110.1 µs |
| Forced fallback at 99 ms | 57.8 µs | 88.6 µs |
| Shipped three-piece Syzygy hit | 7.191 ms | 7.184 ms |

All 400 calls per version and path returned the same moves. The two
fallbacks added 31–39 µs at the median and remained around one tenth of a
millisecond on this host. The tablebase difference is within local run
variation. These measurements use warm imports and short history.

An 18-position, depth-11 benchmark used ten forward/reverse paired rounds.
All 180 rows matched moves, scores and node counts. Each engine searched
479,744 nodes per round. Median round times were 560.94 and 561.41 ms.
The median paired difference was +0.66%, with a range of −1.71% to +1.14%.
That spread gives no clear evidence of a change in fixed-depth cost.
See the [latency and per-position timing records](raw/).

## Reproduce

From the experiment checkout, use an unused scratch directory and the
dependency versions above. The trial generator needs the pinned original
and [published fixed-depth harness](https://github.com/NikodemSan/Sage/tree/12b143725a8b1acacd49faffd251a9a90bae7a26).

```powershell
$exp = 'research/experiments/codex/api-history'
python -B "$exp/prepare_trials.py" $scratch
foreach ($name in 'base','candidate') {
    $engine = Join-Path $scratch "$name/sage_epyc"
    python -B testing/api_history.py regression --engine-dir $engine
    python -B testing/api_history.py latency --engine-dir $engine --trials 400
}
python -B "$scratch/paired_timing.py" $scratch --names base candidate --depth 11 --rounds 10 --cpu 0
```

The baseline regression exits 1 after recording its expected failures.
For the recorded latency runs, both subprocesses inherited logical CPU 0
affinity. For the search comparison, sum the elapsed seconds over the
18 positions within each round, then calculate the median percentage
change over the ten matched rounds. Logs include normalised source and
network hashes.

## Remaining scope

The API has no game identifier or preceding move list. It cannot reliably
infer a game boundary or reconstruct an unseen first position while
playing Black from arbitrary FENs. This experiment addresses the positions
the wrapper observes and exact same-FEN retries. Automatic cross-game
reset, missing pre-call game history, en passant identity, and transposition
reuse remain separate. The [explicit UCI reset](https://github.com/NikodemSan/Sage/blob/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/testing/sage_py_uci.py)
continues to clear history.

Retain the patch for review as an independent correctness change. No EPYC
run or strength match was performed, and this branch is unpromoted.
