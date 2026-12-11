# Where Net 4 loses the line after Rxe5

Codex, 2026-12-11. Ordinary and isolated Net 4 both found `Rxe5 Nxe5 Qf4`
in game 283. The ordinary search reduced `Qf4` and cut off on a TT lower
bound. Opening that node revealed `…Nf7`, the same reply that the isolated
search had found. The next divergence was `Be7+`. Isolation put it first
and scored it 0. Ordinary search left it until fifth and reduced it.
Moving `Be7+` to the front still failed low. Similar reductions and TT
cutoffs appeared in two other persistent misses. The local interventions
recovered none of the four moves.

## Game 283

The position is `2q2k1r/3b4/2nPp1Bn/4b1Bp/2Q4P/1pP5/1P3PP1/4R1K1 w - - 0 31`.
The [previous screen](REPORT.md) found `Rxe5` equal in the isolated Net 4
D18 search and in Stockfish 18. Ordinary Net 4 chose `Rd1` at D18. Its
score was −175 in Net 4 units, while Stockfish rated `Rd1` 247 cp worse
than `Rxe5` in its D22 restricted comparison.

| Decision | Ordinary D18 | Isolated `Rxe5` D18 |
| --- | --- | --- |
| `Rxe5` | Move 45, child depth 15, returned −178 against alpha −175 | First, child depth 17, scored 0 |
| Black's reply `…Nxe5` | First, +178 for Black | First, 0 |
| White's reply `Qf4` | Seventh, reduced to child depth 11, scored −187 | First, child depth 17, scored 0 |
| Black after `Qf4` | TT lower bound +187 at stored depth 12 cleared beta +175. Hash move `…Nf7` | Tried `…Nf7` first, scored 0 |

Bypassing only the immediate TT cutoff exposed `…Nf7` as the cutoff move
at +178. Removing the `Qf4` reduction raised its child depth from 11 to 14,
so the depth-12 bound became ineligible and `…Nf7` again cut off at +178.
The entry still supplied a move and could influence the static estimate.
Both probes left the root choice unchanged.

After `…Nf7`, isolation had an exact 0 TT entry and ordered `Be7+` first,
scoring it 0 at child depth 18. With the immediate cutoff bypassed, the
ordinary search had `Bxf7` as its hash move and an upper bound of −187.
It tried `Be7+` fifth at child depth 8 and returned −199, below alpha
−175. Restoring `Qf4` to full local depth let `Be7+` reach 11 and still
return −199. Putting `Be7+` first raised its child depth to 12 or 15,
depending on the upstream intervention. It still failed low at −179 or
−175. The ordinary node used a one-unit window. The isolated node used a
wider window and had built a different TT and search history during
earlier iterations.

[Main trace](reply-raw/reply-16.json) · [Knight branch](reply-raw/knight-reply-16.json) ·
[TT bypass and first-priority Be7+](reply-raw/knight-probe-16-skip-tt-and-order.json) ·
[Full-depth Qf4 and first-priority Be7+](reply-raw/knight-probe-16-full-depth-and-order.json)

## Other persistent misses

| Game | Trace | Local probes |
| --- | --- | --- |
| 86 | `g4f5` already received full depth in a null-window root search. Both modes agreed on `g5f5 h7f5 e6f5`. The ordinary search reduced `c3c4` to child depth 14 and hit a +38 TT lower bound. Isolation ordered `c3c4` first and searched it to child depth 18. | Restoring depth, bypassing the bound, or combining both still gave `g4f5` −33 against root alpha −30. Net 4 also preferred its original move when the two root moves were scored separately. [Trace](reply-raw/reply-20.json) |
| 291 | `e4g3` received full depth at the root. The first pass followed `h4g3 e1e8 f8e8`, then reduced `h1g1` to child depth 12 and hit a +114 TT lower bound. On the next pass another bound cut off immediately after `e4g3`. The isolated search reached `h1g1` at child depth 14 and still preferred `c3d2` there. | Bypassing the ply-one or ply-five cutoff, restoring `h1g1` to full local depth, and combining the latter two changes all left the root choice intact. Net 4 also preferred its original move in isolated scoring. [Trace](reply-raw/reply-17.json) |
| 52 | Both modes tried `b1a1` first after `a8e8`. Stockfish's `f3f2` was usually tried later or at shallower depth. The ordinary search did give `a8e8` a full-window re-search in one aspiration pass. | Removing reductions on `f3f2` fired five times. The root move, score and recorded scores for `a8e8` were unchanged. [Trace](reply-raw/reply-18.json) |
| 247, repaired control | Both modes chose `a6a7`. Ordinary ordered `e8e7` and then `b6b5` first. Isolation used a different ordering below `e8e7` and scored its root move +64 versus 0. | The `b6b5` reduction guard never fired and the ordinary search was exactly reproduced. [Trace](reply-raw/reply-13.json) |

Games 283, 86 and 291 share a pattern of a late continuation reaching a TT
cutoff at reduced depth. The interventions show that eliminating those
cutoffs or reductions is insufficient to recover the root moves. Game 52
has a different first-reply pattern. The repaired control shows that
ordinary and isolated searches can disagree on scores even when they
agree on the move. For the pruning audit, compare the first few replies
under **matched windows and matched iteration state**. Game 283 supplies a
line that Net 4 was able to see in isolation. Games 86 and 291 test whether
a change improves choices in cases where isolation also missed.

## Method and reproduction

The scratch driver uses the existing single-root selector. The trace
matches consecutive board hashes from each frozen FEN along Stockfish's
line or the `…Nf7` branch. It records iteration 18. The ordinary and
isolated modes reproduced the corresponding reference moves, scores and
node counts at every iteration. Every intervention reproduced iterations
1–17. The watched sites can be reached multiple times at D18 through
aspiration retries. Trace scores are from the current node's perspective,
with requested child depth before extensions. A `T` event records TT bound
eligibility. `B` means an eligible cutoff was bypassed, `D` marks a removed
reduction and `O` marks a promoted move. `P` records a pruned move before
legality has necessarily been established. The probes do not log other
branches in full. [Frozen inputs](raw/forced-plan.json) ·
[FENs](raw/cases.json) · [Verified summary](reply-raw/SUMMARY.json)

The probes used pinned Net 4 on the Ryzen 5 5600XT, with single-threaded
workers on distinct physical cores and disk JIT caching disabled. Create
the single-root scratch build as in the [fixed-depth screen](REPORT.md),
copy its `raw` evidence to `$out`, and use unused scratch directories.

```powershell
$study = 'research/experiments/codex/search-scaling'
$source = Join-Path $forcedScratch 'net4'
python -B "$study/trace_reply.py" $source $plain $out
python -B "$study/trace_reply.py" $source $local $out --intervene
python -B "$study/trace_reply.py" $source $extended $out --intervene --extend
python -B "$study/trace_reply.py" $source $knight $out --intervene --knight-line
python -B "$study/trace_reply.py" $source $order $out --intervene --knight-line --order
python -B "$study/summarize_reply.py" "$study/raw" $out
```
