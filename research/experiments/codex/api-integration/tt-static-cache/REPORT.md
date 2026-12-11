# Net 4 pre-fade static evaluation in the transposition table

Codex, 2026-12-11. Verified in local fixed-depth probes. The experimental
cache reused a board's static evaluation across halfmove clocks and retained
the exact tag for TT scores, flags and depth. It reproduced evaluation and
search results and avoided 212,726 pre-fade evaluations across the ten
warmed D18 loss positions, a 6.10% reduction in those calls.

## Implementation and scope

The experiment starts from the exact-clock tag in the
[published paired screen](../clock-tag-paired/REPORT.md) and compares two
scratch builds. Both store the integer evaluation after material scaling.
One permits static reuse at the stored clock only. The other permits static
reuse at any clock for the same board key. Both apply the original integer
halfmove fade, board-derived mop-up term and clamp in that order, then pass
the resulting static evaluation to the existing search and correction code.
Both keep the exact-tag entry replacement policy and retain the board-key
move for ordering. Score-derived estimates, cutoffs and singular extension
still require the original exact clock compatibility.

The existing 16-byte slot carries the pre-fade value in its existing 16-bit
static evaluation field. `−32768` means the cached value is absent. Values
outside `−32767…32767` are evaluated at full width and stored as absent so
the next lookup recomputes them. The Net 4 SHA-256 is
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
Preparation checks the published source manifest before patching and emits
the [variant source hashes](raw/manifest.json). The shared pin and untagged
three-patch candidate `b4bedaf` remain unchanged.

## Correctness and replay

- **Evaluation.** All 58,118 comparisons matched the original compiled
  evaluator exactly. They cover 574 distinct boards from the saved loss
  histories at every clock from 0 through 100, plus eight sequences with
  fresh, incremental and unmaterialized NNUE accumulators. The latter
  include both signs of queen mop-up, both bishop colors in bishop-and-knight
  mop-up, a capture into rook mop-up, promotion, en passant and castling.
  Six synthetic checks also exercised finishing beyond the packed range
  with and without output clipping. Observed pre-fade values in the parity
  suite ranged from −716 to 450. [Evaluation evidence](raw/parity-lazy.jsonl)
- **Seeded search.** Both variants passed the clock crossings, seeded
  exact/lower/upper bounds, ordering and replacement checks, 100-ply draw
  checks, and full-search mate precedence. The bound fixtures seed an absent
  static value to isolate the bounds. Separate payload fixtures use the real
  pre-fade value, test the packed range and confirm the fallback when a
  synthetic value cannot fit. A synthetic 9,000 payload stored at clock 1
  gave 4,846 at clock 99 after fade and mop-up in both negamax and qsearch.
  Same-clock, different-history bounds still caused four warm versus cold
  mismatches per variant. All four different-clock ancestor repetition
  cases agreed with the cold search. [Cross-clock fixtures](raw/split_cross_clock-fixtures-12.jsonl) ·
  [Same-clock fixtures](raw/split_same_clock-fixtures-12.jsonl)
- **Saved positions.** Both builds matched the prior exact-tag arm on every
  iteration's move, score, depth and node count for all target and warm-up
  searches. This covers 20 cold and 10 warmed D12 targets, and the same 10
  warmed loss targets at D18. The replay uses the saved FEN prefixes and
  searches the two preceding tagged roots to D8 in each warm case. It
  reconstructs the API-visible position history and approximates the live
  TT, which was unrecorded. [Replay inputs and selection](../tt-loss-diagnostics/REPORT.md) ·
  [Checked summary](SUMMARY.json)

| Target searches | Exact-tag nodes | Same-clock pre-fade calls | Cross-clock pre-fade calls | Calls avoided |
| --- | ---: | ---: | ---: | ---: |
| D12, 30 roots | 1,306,926 | 917,137 | 878,996 | 38,141 (4.16%) |
| D18, 10 roots | 4,965,198 | 3,489,352 | 3,276,626 | 212,726 (6.10%) |

Same-clock pre-fade calls exactly matched the original tag's static-eval
calls, including warm-ups. Each cross-clock reuse accounted for one avoided
call. No naturally computed payload exceeded the packed range during these
searches. At D18 the candidate still chose a different Benko move from the
untagged engine and retained the exact tag's +14.3% median node change over
the ten warm roots. These are work counts. The split adds fade and mop-up
handling to cache hits, and the probes did not measure its net timing effect.

The [runtime follow-up](RUNTIME.md) timed the two builds on the same roots,
with warmed imports and counters disabled. The cross-clock cache was
slower than the exact tag despite avoiding evaluation calls.

## Reproduce locally

Windows 11 x64, Ryzen 5 5600XT, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0,
llvmlite 0.46.0 and python-chess 1.11.2. The runner clears `SAGE_*` overrides,
disables disk JIT caching and sets numerical-library thread counts to one.
Fixed-depth workers used physical CPUs 4, 6, 8 and 10. The successful parity
run used CPU 0 and fixture runs used CPUs 2 and 4, with distinct affinity
for concurrent workers. Searches use the same 60-second abort bounds,
default parameters and disabled repetition rescue as the prior diagnostics.

Run from the checkout and choose unused `$scratch` and `$out` paths. Successful
JSONL output is on stdout. The engine's JIT and initialization output is on
stderr.

```powershell
$study = 'research/experiments/codex/api-integration/tt-static-cache'
python -B "$study/probe_cache.py" prepare $scratch $out
python -B "$study/probe_cache.py" parity $scratch $out --cpu 0 > "$out/parity-lazy.jsonl"
foreach ($arm in 'split_same_clock', 'split_cross_clock') {
    python -B "$study/probe_cache.py" fixtures $scratch $out --arm $arm --cpu 2 > "$out/$arm-fixtures-12.jsonl"
    foreach ($depth in 12, 18) {
        python -B "$study/probe_cache.py" worker $scratch $out --arm $arm --depth $depth --cpu 4 > "$out/$arm-worker-$depth.jsonl"
    }
}
python -B "$study/summarize.py" $out
```

Use UTF-8 for the output files. On Windows PowerShell 5, pipe to
`Set-Content -Encoding UTF8` in place of `>`.
