# Time management

[Back to the index](README.md)

The competition clock is 120 s plus 0.5 s per move. The engine sets two limits
per move, then decides after each depth whether to continue.

## The two limits

[budget](../../zengine.py#L440). All times in milliseconds; `ply` is the number of
half-moves implied by the FEN's move number.

```
usable     = max(time_left - 150, 50)
moves_left = max(14, 32 - ply // 4)
soft       = usable / moves_left + 500 × 0.9
soft       = min(soft, usable × 0.25)
hard       = min(usable × 0.4, soft × 4)
if usable < 3000:
    soft = min(soft, usable × 0.08)
    hard = min(hard, usable × 0.2)
soft = max(soft, 5);  hard = max(hard, 10)
```

The 500 ms increment is written into [get_move](../../agent.py#L95). The engine
is not told the real increment. The local [UCI wrapper](testing.md) patches this
for matches at other increments.

`TM_MOVES_BASE` 32, `TM_MOVES_MIN` 14 and `TM_INC_FRACTION` 0.9 are constants in
`zengine.py`, not `params.json` settings.

## Worked examples

Computed by calling `zengine.budget` in this build:

| Time left | Ply | Soft (target) | Hard (ceiling) | Why |
| ---: | ---: | ---: | ---: | --- |
| 120,000 | 0 | 4,195 | 16,781 | 32 moves assumed left |
| 100,000 | 20 | 4,148 | 16,593 | 27 moves left |
| 60,000 | 40 | 3,170 | 12,682 | 22 moves left |
| 30,000 | 80 | 2,582 | 10,329 | floor of 14 moves left |
| 5,000 | 100 | 796 | 1,940 | hard capped at 40% of usable time |
| 2,000 | 60 | 148 | 370 | emergency caps under 3 s |

Under 100 ms left, no search happens at all.

## Should it go deeper?

After each completed depth the soft limit is multiplied by a factor, and the
search stops if the time used already exceeds the result
([zengine.py](../../zengine.py#L297)). The hard limit is checked inside the
search, so a depth that starts late can be cut off part way.

| Part | Rule | On? |
| --- | --- | --- |
| Stability | factor 1.0 if the best move just changed; 0.5 if unchanged for 1 or 2 depths; 0.4 from 3 | yes |
| Effort (`TM_EFFORT`) | from depth 8, multiply by `clamp((1.5 - share) × 1.4, 0.6, 1.6)`, where `share` is the best move's part of the positions searched, counted across this move's successful root searches | yes |
| Falling score (`TM_FALL`) | from depth 6, `fall` is the largest drop compared with the previous depth, three depths earlier, or the previous move's score. Multiply by `min(1.6, 1 + max(0, fall - 10) / 100)` | yes |
| Sharp drop | factor 1.2 after a drop of 50 | replaced by `TM_FALL` |
| `TM_STABILITY` | a smoother version of stability | **off** |
| `TM_FINISH` | lets a nearly finished depth run past the hard limit (`TM_FINISH_EXT` 125%) | **off** |

With `TM_FALL` and `TM_EFFORT` the factor can reach 1.0 × 1.6 × 1.6 = 2.56,
still below the hard limit of 4 × soft in the normal case.

### Examples of the factor

Soft limit 4,195 ms (the start of a game); the arithmetic follows the rules above:

| Situation | Calculation | Stop once elapsed exceeds |
| --- | --- | ---: |
| Move unchanged for 3+ depths, 90% of effort on it, score steady | 0.4 × 0.84 × 1.0 | 1,410 ms |
| Move unchanged 1 depth, 50% of effort, steady | 0.5 × 1.4 × 1.0 | 2,937 ms |
| Move just changed, 30% of effort, score fell 60 cp | 1.0 × 1.6 × 1.5 | 10,069 ms |

A real example is in [How it thinks](how-it-thinks.md): the move was settled, and
the search stopped after about 1.6 s of a 4.2 s target.

## Other stops

- Only one legal move: played at once.
- A mate score at depth 4 or more.
- The [anti-repetition search](search.md#anti-repetition) uses only what remains
  before the hard limit, at most 80 ms.

## Evidence

Records give `TM_FALL` and `TM_EFFORT` positive results in isolation
([Results](results.md#switch-tests-against-the-development-player)) and
`TM_STABILITY` about zero. All time-management tests depend on the clock used;
a result at a fast clock need not carry to 120 s + 0.5 s.
