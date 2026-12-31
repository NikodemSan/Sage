# Settings

[Back to the index](README.md) · [Search](search.md)

## How a value is chosen

[zsearch.py](../../zsearch.py#L108) holds the defaults in `PARAMS`.
[_load_params](../../zsearch.py#L167) then applies, in this order:

1. [params.json](../../params.json), which overrides the defaults;
2. the environment variable `SAGE_PARAMS="NAME=value,NAME=value"`, which
   overrides both.

The value is converted to the type of the default. Unknown names are silently
ignored. All are read once, before compilation.

**Reading only the defaults is misleading:** several features that are 0 (off)
in the code are switched on by `params.json`.

## Switched off in this build

`RAZOR`, `RFP_MID`, `QS_MID`, `SPROB`, `DEEPER`, `CONT4`, `PRIOR_BONUS`,
`TM_STABILITY`, `TM_FINISH`, `TTPV`, `NEGEXT`, `CAPFUT`, `ASP_MID`, `TT_WAY2`,
and the weight `CORR_MINOR_W`.

Switched on only by `params.json`: `TM_FALL`, `TM_EFFORT`, `PAWNHIST`,
`CORR_MODE`, `OPPW`, `HINDSIGHT`.

## All search parameters

"Default" is the code, "params.json" the override (a dash means none), "In use"
the effective value. About "Tuned?": the record says two rounds of
[SPSA](glossary.md#spsa) tuned 20 search settings but does not list their names.
`params.json` holds exactly 20 numbers besides the six switches, so those are
marked "SPSA (inferred)".

| Name | Default | params.json | In use | Meaning | Tuned? |
| --- | ---: | ---: | --- | --- | --- |
| `RFP_DEPTH` | 8 | – | 8, on | Reverse futility applies up to this depth | no record |
| `RFP_MARGIN` | 75 | 67 | 67, on | Margin per depth | SPSA (inferred) |
| `RFP_IMPROVING` | 60 | 66 | 66, on | Margin removed when improving | SPSA (inferred) |
| `NMP_BASE` | 3 | 3 | 3, on | Null-move reduction, fixed part | SPSA (inferred) |
| `NMP_DEPTH_DIV` | 3 | 3 | 3, on | Null move: one more ply of reduction per this much depth | SPSA (inferred) |
| `NMP_EVAL_DIV` | 200 | 208 | 208, on | Null move: extra ply per this much evaluation above beta | SPSA (inferred) |
| `NMP_VERIFY_DEPTH` | 12 | – | 12, on | Depth from which a null cut is verified | no record |
| `IIR_DEPTH` | 4 | – | 4, on | Reduce when no hash move, from this depth | no record |
| `SE_DEPTH` | 7 | – | 7, on | Singular test from this depth | no record |
| `SE_MARGIN` | 2 | 2 | 2, on | Singular threshold per depth | SPSA (inferred) |
| `SE_DOUBLE_MARGIN` | 25 | 17 | 17, on | Extra failure needed for a double extension | SPSA (inferred) |
| `LMR_BASE` | 0.8 | 0.646 | 0.646, on | Reduction table, constant | SPSA (inferred) |
| `LMR_DIV` | 2.2 | 2.368 | 2.368, on | Reduction table, divisor | SPSA (inferred) |
| `LMR_HIST_DIV` | 8000 | 7068 | 7068, on | History points per ply of reduction | SPSA (inferred) |
| `LMP_BASE` | 3 | 5 | 5, on | Late move pruning, constant in the move limit | SPSA (inferred) |
| `FUT_BASE` | 100 | 118 | 118, on | Futility margin, constant | SPSA (inferred) |
| `FUT_MULT` | 100 | 106 | 106, on | Futility margin per reduced depth | SPSA (inferred) |
| `HIST_PRUNE` | 3000 | 3237 | 3237, on | History pruning threshold per depth | SPSA (inferred) |
| `SEE_QUIET` | 25 | 26 | 26, on | Allowed loss for quiet moves (times reduced depth squared) | SPSA (inferred) |
| `SEE_CAPTURE` | 90 | 92 | 92, on | Allowed loss for captures (times depth) | SPSA (inferred) |
| `QS_FUTILITY` | 150 | 145 | 145, on | Quiescence capture margin | SPSA (inferred) |
| `HIST_BONUS_MULT` | 250 | 302 | 302, on | History bonus per depth | SPSA (inferred) |
| `HIST_BONUS_SUB` | 200 | – | 200, on | Subtracted from the history bonus | no record |
| `HIST_BONUS_MAX` | 2000 | 2214 | 2214, on | Largest history bonus | SPSA (inferred) |
| `ASP_WINDOW` | 25 | 12 | 12, on | Starting half-width of the aspiration window | SPSA (inferred) |
| `CORR_MODE` | 0 | 1 | 1, **on** | Correction history from pawns, pieces and recent moves (0 = pawns only) | switch or value tested in matches |
| `CORR_RATE` | 40 | – | 40, on (with CORR_MODE) | Correction learning speed | no record |
| `CORR_PAWN_W` | 32 | – | 32, on (with CORR_MODE) | Weight of the pawn term | no record |
| `CORR_NP_W` | 32 | – | 32, on (with CORR_MODE) | Weight of the non-pawn terms | no record |
| `CORR_CONT_W` | 32 | – | 32, on (with CORR_MODE) | Weight of the recent-moves term | no record |
| `CORR_MINOR_W` | 0 | – | 0, off | Weight of the minor-piece term | no record |
| `RAZOR` | 0 | – | 0, off | Razoring margin | switch or value tested in matches |
| `RFP_MID` | 0 | – | 0, off | Return a softer score from reverse futility | switch or value tested in matches |
| `QS_MID` | 0 | – | 0, off | Return a softer score from stand pat | switch or value tested in matches |
| `SPROB` | 0 | – | 0, off | Small probcut margin | switch or value tested in matches |
| `DEEPER` | 0 | – | 0, off | Deeper or shallower re-search after a reduced search | switch or value tested in matches |
| `CONT4` | 0 | – | 0, off | Continuation history four plies back | no record |
| `PRIOR_BONUS` | 0 | – | 0, off | Bonus for the previous move when a node fails low | switch or value tested in matches |
| `PAWNHIST` | 0 | 1 | 1, **on** | Move history per pawn structure | switch or value tested in matches |
| `TM_STABILITY` | 0 | – | 0, off | Smoothed stability time factor | switch or value tested in matches |
| `TM_FALL` | 0 | 1 | 1, **on** | Longer thinking when the score falls | switch or value tested in matches |
| `TM_EFFORT` | 0 | 1 | 1, **on** | Best-move effort counted over the whole search | switch or value tested in matches |
| `TM_FINISH` | 0 | – | 0, off | Let a nearly complete depth pass the hard limit | no record |
| `TM_FINISH_EXT` | 125 | – | 125, unused (TM_FINISH off) | Extended hard limit in percent | no record |
| `TTPV` | 0 | – | 0, off | Remember lines that were on the principal variation | switch or value tested in matches |
| `LMR_CUT` | 1 | – | 1, on | Extra reduction at cut nodes | no record |
| `NEGEXT` | 0 | – | 0, off | Extra negative extensions | switch or value tested in matches |
| `CAPFUT` | 0 | – | 0, off | Capture futility margin | switch or value tested in matches |
| `OPPW` | 0 | 25 | 25, **on** | Reverse futility margin removed when the opponent worsened | switch or value tested in matches |
| `HINDSIGHT` | 0 | 1 | 1, **on** | Revise the previous reduction | switch or value tested in matches |
| `ASP_MID` | 0 | – | 0, off | Narrow the other side on an aspiration fail low | switch or value tested in matches |
| `ASP_MULT` | 3.0 | – | 3.0, on | Aspiration widening factor | no record |
| `TT_WAY2` | 0 | – | 0, off | Two hash entries per slot | switch or value tested in matches |
| `TT_BITS` | 23 | – | 23, on (23 = 128 MiB) | Hash table has 2^this entries | no record |

The file [testing/spsa_params.json](../../testing/spsa_params.json) is the
configuration of an earlier tuning run on Sage 2, not of Sage 6.

## Constants in the code

These cannot be set from `params.json`.

| Name | Value | Meaning | File |
| --- | --- | --- | --- |
| `TM_MOVES_BASE`, `TM_MOVES_MIN` | 32, 14 | Moves assumed left | zengine.py |
| `TM_INC_FRACTION` | 0.9 | Share of the increment spent | zengine.py |
| `TM_NODE_MIN_DEPTH` | 8 | Effort factor starts | zengine.py |
| `TM_NODE_BASE`, `TM_NODE_MULT` | 1.5, 1.4 | Effort factor formula | zengine.py |
| `TM_NODE_MIN`, `TM_NODE_MAX` | 0.6, 1.6 | Effort factor limits | zengine.py |
| `ANTI_REPEAT_MIN_SCORE`, `_RESCUE_FLOOR` | 150, 100 | Scores for the rescue search | zengine.py |
| `ANTI_REPEAT_MIN_DEPTH`, `_MAX_DEPTH`, `_MAX_MS` | 6, 8, 80 | Its depth and time | zengine.py |
| `MOPUP_MAX_PIECES`, `_MIN_MATERIAL` | 6, 500 | When mop-up applies | zeval.py |
| `MOPUP_EDGE_WEIGHT`, `_KING_WEIGHT` | 16, 8 | Mop-up strength | zeval.py |
| `HIST_MAX` | 16384 | History limit | zsearch.py |
| `CORR_SIZE`, `CORR_LIM` | 16384, 1024 | Correction table size and limit | zsearch.py |
| `TB_MAX_PIECES` | 4 | Tablebase lookup | agent.py |

## Environment variables

For experiments and checks. A competition run is expected to have none set.

| Variable | Default | Effect |
| --- | --- | --- |
| `SAGE_PARAMS` | empty | Override search parameters |
| `SAGE_STAGE3_FAST_LEGAL` | 1 | Try king moves first when testing for any legal move |
| `SAGE_STAGE3_CORRECTIONS` | 1 | Dead-material draws in the search (not correction history) |
| `SAGE_STAGE3_CACHE_CHAINS` | 1 | Only reported in `last_info`; changes nothing |
| `SAGE_STAGE3E_MOPUP` | 1 | Mop-up term |
| `SAGE_STAGE3ER2_ANTI_REPEAT` | 1 | Anti-repetition search |
| `SAGE_ATOMIC_REFCOUNT` | 0 | 1 keeps Numba's atomic reference counts |
| `SAGE_VNNI` | 1 | 0 disables the VNNI path |
| `SAGE_PLAIN` | 0 | 1 uses the slow scalar output layer |
| `SAGE_AHEAD` | 0 | Experimental prefetch distance in accumulator updates |

`STAGED_TT` is a constant `False` that is only reported.
