# Search

[Back to the index](README.md) · [Settings table](settings.md) · [Glossary](glossary.md)

The search is [alpha-beta](glossary.md#alpha-beta) in
[negamax](glossary.md#negamax) form. Scores are in centipawns from the side to
move. `alpha` is the score already secured; `beta` is the score at which the
opponent would avoid this line. Values below are those of this build
(`params.json` over the defaults).

A **PV node** is one searched with an open window (`beta - alpha > 1`). A
**cut node** is one expected to fail high. **Static evaluation** is the score of
a position without searching.

## 1. The driver: iterative deepening

[Engine.search](../../zengine.py#L162)

| Feature | What it does | Settings and values |
| --- | --- | --- |
| Preparation | New search generation; clears the search stack and [killers](glossary.md#killer-move). History tables and the hash table are kept from earlier moves | |
| One legal move | Returns it without searching | |
| Iterative deepening | Depth 1 upwards, to 64 | |
| [Aspiration window](../../zengine.py#L225) | From depth 5, searches a narrow window around the previous score; on failure widens that side by `ASP_MULT` and searches again | `ASP_WINDOW` 12, `ASP_MULT` 3.0, `ASP_MID` 0 (off) |
| Partial round | If time runs out, a move that had already beaten the window in the unfinished round is used; otherwise the last finished round's move | |
| Mate found | Stops when a mate score appears at depth 4 or more | |
| Whether to go deeper | See [Time management](time-management.md) | `TM_EFFORT` 1, `TM_FALL` 1, `TM_STABILITY` 0, `TM_FINISH` 0 |
| [Anti-repetition](../../zengine.py#L361) | See below | `ANTI_REPEAT_*` |

### Anti-repetition

Runs after the normal search, only if all of these hold: depth at least 6, score
at least +150, halfmove clock at least 4, the chosen move returns to a position
already seen in the game, and some other legal move does not. It then searches
again without any repeating root move, to at most depth 8, with a hard budget of
at most 80 ms (80% of the time left to the hard limit, skipped under 12 ms). The
new move is used only if that search reaches depth 6 with a score of at least
+100. `SAGE_STAGE3ER2_ANTI_REPEAT=0` turns it off.

## 2. A normal node: `negamax`, in order

[negamax](../../zsearch.py#L984)

### 2.1 Immediate answers

| Step | What it does | Line |
| --- | --- | --- |
| Dead material | Scores 0 for king against king, king and one minor piece, or bishops all on one colour with no knights (at most 4 pieces). Controlled by the environment flag `SAGE_STAGE3_CORRECTIONS`, despite its name | [L1006](../../zsearch.py#L1006), [common_dead_material](../../zsearch.py#L720) |
| Fifty moves and repetition (not at the root) | Scores 0, or mate if the side to move is in check with no legal move. One earlier occurrence inside the searched line is enough; positions from the real game must occur twice before | [L1016](../../zsearch.py#L1016), [is_repetition](../../zsearch.py#L624) |
| Depth limit | At ply 120 returns the static evaluation | |
| [Mate distance pruning](glossary.md#mate-distance-pruning) | Narrows the window so a longer mate is not searched when a shorter one is known | [L1025](../../zsearch.py#L1025) |
| [Check extension](glossary.md#extension) | In check: depth + 1 | [L1037](../../zsearch.py#L1037) |
| Horizon | Depth 0 or less: go to [quiescence](#3-quiescence-search) | |
| Clock | Every node counts; the time is read every 256th check | [check_time](../../zsearch.py#L675) |

### 2.2 Hash table and static evaluation

| Step | What it does | Settings |
| --- | --- | --- |
| [Probe](../../zsearch.py#L1054) | If the entry is deep enough and its bound settles the question, returns it (not at PV nodes). Otherwise keeps its move to try first | `TT_BITS` 23, `TT_WAY2` 0 (off), `TTPV` 0 (off) |
| [Static evaluation](../../zsearch.py#L1087) | Network score plus [correction history](#5-correction-history). The hash table's score replaces it when its bound allows | `CORR_MODE` 1 |
| [Improving](../../zsearch.py#L1118) | True if the evaluation is higher than two plies ago (four if that was in check) | |
| Killer reset | Clears killer moves two plies down | |
| [Opponent worsening](../../zsearch.py#L1128) | True if this evaluation is better for us than the parent's by more than 2 | used by `OPPW` and `HINDSIGHT` |
| Hindsight | If the move leading here was reduced by 3 or more and the opponent did not worsen: depth + 1. Else if reduced by 2 or more, depth is at least 2, and this and the parent's evaluation add to more than 120: depth - 1 | `HINDSIGHT` 1 |

### 2.3 Pruning before any move is tried

None of these apply at PV nodes, in check, or during a singular test.

| Step | What it does | Settings |
| --- | --- | --- |
| [Razoring](../../zsearch.py#L1147) | **Off.** Would drop to quiescence when far below alpha | `RAZOR` 0 |
| [Reverse futility](../../zsearch.py#L1155) | Up to depth 8, returns the static evaluation if it beats beta by a margin: `67 × depth`, minus 66 if improving, minus 25 if the opponent worsened | `RFP_DEPTH` 8, `RFP_MARGIN` 67, `RFP_IMPROVING` 66, `OPPW` 25, `RFP_MID` 0 (off) |
| [Null move](../../zsearch.py#L1170) | From depth 3, when the evaluation is at least beta, also at least `beta - 20 × depth + 180`, the side has a piece besides pawns and king, and the previous move was not a null move: pass, and search reduced by `3 + depth // 3 + min(3, (eval - beta) // 208)`. A fail high cuts the node | `NMP_BASE` 3, `NMP_DEPTH_DIV` 3, `NMP_EVAL_DIV` 208 |
| Null verification | At depth 12 or more the cut must be confirmed by a reduced search without null move | `NMP_VERIFY_DEPTH` 12 |

At shallow depth the reverse-futility margin can be negative (depth 1,
improving: 67 - 66), so the rule is very aggressive there.

### 2.4 Depth changes and the hash move

| Step | What it does | Settings |
| --- | --- | --- |
| [Internal iterative reduction](../../zsearch.py#L1179) | No hash move at depth 4 or more: depth - 1 | `IIR_DEPTH` 4 |
| [Small probcut](../../zsearch.py#L1184) | **Off.** | `SPROB` 0 |
| [Singular test](../../zsearch.py#L1196) | Not at the root, depth 7 or more, hash move with a lower or exact bound no more than 3 plies shallower. Searches the other moves at `(depth - 1) // 2` against `hash score - 2 × depth` | `SE_DEPTH` 7, `SE_MARGIN` 2 |

Results of the singular test ([L1285](../../zsearch.py#L1285)):

| Outcome | Effect |
| --- | --- |
| All others fail low | The hash move is extended 1 ply; 2 plies at non-PV nodes if they fail by more than 17 more, and at most 7 such double extensions on one line (`SE_DOUBLE_MARGIN` 17) |
| The threshold itself is at least beta | Return it at once ([multi-cut](glossary.md#multi-cut)) |
| Otherwise, hash score at least beta | Hash move reduced 1 ply (negative extension) |
| `NEGEXT` | **Off.** Would reduce more |

The null move, its verification and the singular test share
[one recursive call](../../zsearch.py#L1206) to keep compile time down.

### 2.5 Move ordering

[score_moves](../../zsearch.py#L530), [pick_next](../../zsearch.py#L591). Moves
are generated pseudo-legal and picked one at a time, best first:

1. The hash move.
2. Good captures: by value of the captured piece, then
   [capture history](glossary.md#history-heuristic). Queen promotions rank high.
3. Two killer moves.
4. The countermove to the previous move.
5. Quiet moves by the sum of from-to history, continuation history for the last
   two moves and pawn-structure history (`PAWNHIST` 1; `CONT4` 0, off).
6. Captures that lose material by [SEE](glossary.md#see).
7. Under-promotions.

### 2.6 Pruning inside the move loop

[L1360](../../zsearch.py#L1360). Never at the root, never before one legal move
has been searched, and not when every result so far is a forced loss.
`lmr_d` is the depth the move would get after its table reduction.

| Rule | Quiet moves are skipped when | Settings |
| --- | --- | --- |
| [Late move pruning](glossary.md#late-move-pruning) | depth ≤ 8 and moves tried ≥ `5 + depth²` (half that if not improving) | `LMP_BASE` 5 |
| [Futility](glossary.md#futility-pruning) | not in check, `lmr_d` ≤ 8, evaluation + 118 + 106 × `lmr_d` ≤ alpha | `FUT_BASE` 118, `FUT_MULT` 106 |
| History | `lmr_d` ≤ 4 and history < -3237 × depth | `HIST_PRUNE` 3237 |
| SEE | `lmr_d` ≤ 8 and the move loses more than 26 × `lmr_d`² | `SEE_QUIET` 26 |

| Rule | Captures and promotions are skipped when | Settings |
| --- | --- | --- |
| Capture futility | **Off.** It lost games in testing | `CAPFUT` 0 |
| SEE | depth ≤ 8, not a "good capture", and it loses more than 92 × depth | `SEE_CAPTURE` 92 |

### 2.7 Making the move

The move is played, the hash entry of the child is prefetched, and the network's
bookkeeping is noted ([nn_commit](../../zeval.py#L543)); the actual update waits
until a score is needed. During the anti-repetition search, repeating root moves
are skipped here.

### 2.8 Late move reductions and re-searches

[L1417](../../zsearch.py#L1417). From the second legal move, at depth 3 or more,
for quiet moves and moves that are not good captures. The base value is a table:
`int(0.646 + ln(depth) × ln(move number) / 2.368)` (`LMR_BASE`, `LMR_DIV`).

| Adjustment (quiet moves) | Change in reduction |
| --- | --- |
| History | minus `history // 7068` (`LMR_HIST_DIV`) |
| Killer or countermove | -1 |
| Moves that are not quiet | the table value is halved instead of the two rows above |
| PV node | -1 |
| Not improving | +1 |
| Cut node | +1 (`LMR_CUT`) |
| TT-PV | **off** (`TTPV` 0) |
| Gives check | -1 |
| Hash move is a capture or promotion | +1 |

The result is kept between 0 and the new depth minus 1. Then
[principal variation search](../../zsearch.py#L1441): the first move gets the
full window. Others get a reduced "can it beat alpha at all?" search; if it
does, a full-depth narrow search; if that lands inside the window at a PV node, a
full-window search. `DEEPER` (adjusting depth of the re-search) is **off**.

### 2.9 After a cutoff

[L1496](../../zsearch.py#L1496). The bonus is `302 × depth - 200`, at most 2214,
at least 50 (`HIST_BONUS_MULT`, `HIST_BONUS_SUB`, `HIST_BONUS_MAX`).

- Quiet cutoff: update killers, countermove, from-to, continuation and pawn
  history.
- Capture cutoff: update capture history.
- Moves tried earlier get the same amount as a penalty (captures always; quiet
  moves only when the cutoff move was quiet).

Entries use a "gravity" update that keeps them within ±16384
([hist_update](../../zsearch.py#L393)).

### 2.10 Finishing the node

| Step | What it does |
| --- | --- |
| No legal move | Mate if in check, otherwise a draw. In a singular test, returns alpha. A "contempt" term exists but is always 0 |
| [Prior move bonus](../../zsearch.py#L1558) | **Off** (`PRIOR_BONUS` 0) |
| Store | Result, best move, depth and bound go into the hash table. Same position: a much deeper inexact entry from this search is kept. Different position: an entry more than 4 plies deeper from this search is kept |
| Learn | Correction history, below |

## 3. Quiescence search

[qsearch](../../zsearch.py#L793) only tries moves that change the material, so
that positions are judged when quiet.

1. Dead material, ply 120 and fifty-move checks. (It does not check for mate at
   the fifty-move limit, and does not check repetition.)
2. Hash probe: at non-PV nodes any stored depth can answer.
3. Not in check: "stand pat" on the corrected evaluation; if it is at least beta,
   return (`QS_MID` 0, off).
4. Order: hash move, captures by victim then attacker, queen promotion.
5. Skip under-promotions; captures that even with a 145 margin cannot reach alpha
   (`QS_FUTILITY`); and captures that lose material by SEE.
6. In check: all evasions are generated; after two legal moves, further quiet
   evasions are skipped. No legal move means mate.
7. Store at depth 0.

Stalemate is not detected here.

## 4. Static exchange evaluation

[see_ge](../../zsearch.py#L345) answers "does this capture sequence win at least
X centipawns?" without playing it, including pieces revealed behind others.

## 5. Correction history

The engine remembers how wrong its static evaluation was in similar positions and
nudges it. With `CORR_MODE` 1 ([corr_static](../../zsearch.py#L476),
[corr_learn](../../zsearch.py#L494)):

| Looked up by | Weight setting |
| --- | --- |
| Pawn structure | `CORR_PAWN_W` 32 |
| Each side's knights, bishops, rooks, queen and king | `CORR_NP_W` 32 |
| The last two moves | `CORR_CONT_W` 32 |
| Minor pieces and kings together | `CORR_MINOR_W` 0 (off) |

The weighted sum is divided by 1024. Each table entry stays within ±1024, so with
weight 32 one entry moves the score by at most 32 cp, and the four entries in use
(pawn, two non-pawn, last moves) by at most 128 cp. Learning step:
`difference × depth × 40 // 128` (`CORR_RATE`), clipped to ±256. It learns only
when not in check, the best move is quiet or absent, the score is not a mate, and
the bound actually contradicts the evaluation. The functions `corrected` and
`corr_update` are the older pawn-only version, used when `CORR_MODE` is 0.
