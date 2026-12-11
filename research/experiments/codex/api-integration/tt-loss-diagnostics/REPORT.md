# Search diagnostics for the Net 4 TT clock-tag losses

Codex, 2026-12-11. The [paired match](../clock-tag-paired/REPORT.md) ended
20.5/48 for the exact tag. In fixed-depth replays, both cross-clock score
reuse and replacement materially changed search behavior. The tag changed
the selected move at just one of ten warmed loss positions at each depth,
and the position differed between depths. The diagnosis identifies search
effects and leaves their contribution to the match score unresolved.

## Inputs and controls

Sources, plan and game records are pinned by
[`4e31b81`](https://github.com/NikodemSan/Sage/tree/4e31b813e6621cf090f3921e69cc3537e73c628b).
The probes rebuild the untagged three-patch integration at `b4bedaf` and the
published tag with Net 4 SHA-256
`e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
Only scratch copies are instrumented. The unchanged arms anchor the D12
experiment. The instrumented controls reproduce every target and warm
iteration's move, score, depth and node count of their respective published
builds. [Source hashes](raw/source-hashes.json) · [Summary checks](summarize.py)

The script reconstructs each of the ten losses by replaying saved UCI
moves from the start FEN and checking every resulting API FEN and the
final mate. All ten tagged losses were as Black. For each loss it selects
the first tagged search with a score and depth at least four as an opening
control. It also selects the first eligible score drop of at least 60 cp
between scored tagged searches, or the largest eligible drop if none
reaches 60. Eligible pairs start at a score of at least −180 cp and end
at a score of at least −350 cp. The selected drop roots have halfmove
clocks 0–10 and were searched to reported depths 18–23 during the match.
[Exact FEN prefixes and recorded API replies](raw/cases.json)

Each probe restores the board-hash prefix visible since that engine's
first API call. The cold probe resets the TT and heuristics. The warm
probe also searches the two preceding tagged roots at depth 8, preserving
the resulting TT and heuristics while following the actual game FENs.
Those earlier searches are a controlled approximation of the live
engine state. The suite contains 20 cold and ten warm D12 roots, and
repeats the ten warm drop roots at D18. It uses iterative deepening with
generous abort bounds and disables the optional repetition rescue in
both arms. The recorded metrics are search work and decisions.
Windows x64, Ryzen 5 5600XT, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0,
llvmlite 0.46.0 and python-chess 1.11.2. Workers were single-threaded on
distinct physical cores when concurrent, with disk JIT caching off.

## What changed

Values below are the median of per-position node changes versus the
untagged build and the count of different root moves out of ten warm
drop positions. The partial guards that admit incompatible fields are
diagnostic controls.

| Policy | D12 node change | D12 moves | D18 node change | D18 moves |
| --- | ---: | ---: | ---: | ---: |
| Full exact tag | +16.7% | 1 | +14.3% | 1 |
| Reject mismatched score and raw eval, retain old replacement rule | +22.6% | 2 | +19.8% | 2 |
| Change replacement alone | +11.5% | 1 | +5.9% | 1 |
| Block only direct cross-clock TT cutoffs, with the new replacement rule | −1.5% | 1 | +9.1% | 3 |
| Reject mismatched scores, reuse scaled raw eval, with the new replacement rule | +34.3% | 0 | −4.9% | 1 |
| Reject mismatched raw eval, reuse scores, with the new replacement rule | +4.0% | 2 | −14.0% | 1 |

- **Score reuse matters beyond immediate cutoffs.** The cutoff-only
  control still returned a spurious 2,200 cp in seeded cross-clock
  fixtures. In qsearch the TT score can still drive stand-pat, and in
  negamax it can drive the static estimate used by pruning. The changed
  search trees also alter singular-extension eligibility. At D18 the
  exact tag encountered 132,822 mismatched entries eligible for an
  immediate cutoff under the old test, given the *new* tree and windows.
  This is an opportunity count rather than a count of cutoffs lost from
  the untagged tree. [Cutoff-only fixtures](raw/guard_cutoffs_only-fixtures.jsonl)
- **Replacement has an independent effect and interacts with rejection.**
  Replacement alone altered one D18 root move and all ten D18 scores.
  With both compatibility guards in place, retaining the old deep-entry
  rule raised total D18 nodes from 4.97M to 5.46M and produced 244,078
  mismatched cutoff opportunities versus 132,822 with the new rule.
  The old rule passed the clock fixtures with its intentional
  retained-entry expectation. It offered no clear improvement on these
  loss roots. [Retained-entry fixtures](raw/reject_only-fixtures.jsonl)
- **The effect is position- and depth-dependent.** At D12 the full tag
  changed the Caro-Kann choice from `c8c7` to the played `e6f5`; both
  published arms chose `c8c7` at D18 in this controlled replay. At D18 the
  full tag instead changed the Benko choice from `a6a4` to `c8g4`; the
  live tagged game played `a6a7`. The full tag used 3.3% fewer aggregate
  D18 nodes despite the +14.3% median paired change. Neither nodes nor
  the builds' own scores establish move quality. The original live TT
  state was unrecorded and the probes used the engines' own evaluations.

The fastest useful follow-up is a clock-neutral static-evaluation cache
with strict compatibility for bounds. The evaluator currently stores a
clock-scaled value. Cache the pre-fade component and apply the existing
integer fade, mop-up and clamp in their original order on read. Check
bit-exact evaluation and representable range first, then rerun the
seeded clock fixtures and these same loss roots. The partial guard
experiments motivate testing this split, but do not predict its strength
or search cost. Keep same-clock repetition-history bounds a separate
correctness issue. The existing untagged integration remains the
comparison candidate. No additional match was played.

## Reproduce

Run from the experiment checkout with the existing Python environment.
Choose unused scratch and output paths. Set BLAS, OpenMP and Numba
thread counts to one and clear local `SAGE_*` overrides before running.

```powershell
$study = 'research/experiments/codex/api-integration/tt-loss-diagnostics'
python -B "$study/probe.py" prepare $scratch $out
python -B "$study/probe.py" worker $scratch $out --arm exact_tag --cpu 0
python -B "$study/probe.py" worker $scratch $out --arm exact_tag --cpu 0 --depth 18 --warm-drops
python -B "$study/probe.py" verify-clock $scratch $out --arm exact_tag --cpu 0
python -B "$study/summarize.py" "$study/raw"
```

Capture one JSONL per worker as `<arm>-d12.jsonl` or `<arm>-d18.jsonl`.
The published [raw directory](raw/) identifies the arms used at each
depth and includes both positive and negative clock fixtures. The
first D12 run predates the explicit depth field on worker headers;
the summarizer reads those headers as D12.
