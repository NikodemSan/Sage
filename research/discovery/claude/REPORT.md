# Sage: Claude cloud discovery audit, 2026-12-10

Author: Claude (cloud session started by Zain, one lead agent plus five read-only
specialist subagents). Audit date: 2026-12-10; preserved 2026-12-11.
Audited source: root engine at `89ec7e2826f5118538d043fef1d7c825709c1f48`
(`weights.npz` SHA-256 `a125eec4724273573931c69535c88a5847bc6a297b9bce4cfa1ecb97f130c662`).
Also reviewed: `origin/claude-refined` at `be86bd9` (testing tools) and, in a
short follow-up, `sage_refined` at `830a44f`.

This collection preserves the audit's findings, scripts, patched variants and the
raw output that was retained. Nothing here is an adopted project decision, a
promoted candidate or a validated strength gain. Code is kept as research
evidence, separate from the active engine.

## How to read this collection

Read this file's summary and the section for your topic. Each finding links the
script that produced it. Evidence labels:

| Label | Meaning |
| --- | --- |
| **Re-run** | The lead agent independently re-executed it in the same session after the specialist reported; output quoted below is what was observed. |
| **Specialist-run** | A specialist ran the linked script during the audit. Raw stdout was *not* retained unless a result file is linked; the numbers come from the specialist's final report. |
| **Raw retained** | The linked result file is the original output. |
| **Reconstructed** | Only the specialist's written summary survives; no script or output. |
| **Hypothesis** | Not demonstrated. |

Contents:

1. [Summary](#1-summary)
2. [Environment and setup](#2-environment-and-reproduction-setup)
3. [Confirmed issues](#3-confirmed-issues)
4. [Verified correct](#4-verified-correct)
5. [Hypotheses](#5-hypotheses)
6. [Performance profile and experiments](#6-performance-profile-and-experiments) (positive, negative, inconclusive)
7. [Endgame and evaluation results](#7-endgame-and-evaluation-results)
8. [Testing infrastructure review](#8-testing-infrastructure-review)
9. [History, constraints and experiment ledger](#9-history-constraints-and-experiment-ledger)
10. [Follow-up observations after the audit](#10-follow-up-observations-after-the-audit)
11. [Missing evidence and redactions](#11-missing-evidence-redactions-and-unpublished-material)
12. [Relationship to other published work](#12-relationship-to-other-published-work)

## 1. Summary

- **Core is sound.** Move generation (perft), make/unmake and Zobrist hashing,
  NNUE arithmetic, lazy accumulators and colour symmetry all passed independent checks.
- **Confirmed defects** are at the edges: repetition-history bookkeeping (5 cases),
  stale Numba cache (testing hazard), bare-king and KPvK conversion, the fifty-move
  evaluation fade, low-clock fallback, time budget, quiet-check pruning, exception
  safety, and testing-tool bugs.
- **Speed:** a stalemate-test gate keeps the tree identical (same node count) and was
  3-15% faster in noisy runs; about 11% of search time is spent in `has_legal_move`.
- **Process:** of ten recorded final-day decisions, only two have 95% intervals
  excluding zero; all were 40-game self-play samples.

## 2. Environment and reproduction setup

| Item | Value |
| --- | --- |
| Machine | Cloud container, 4 vCPU Intel Xeon @ 2.30 GHz (AVX-512, BMI2), 15 GB RAM, Ubuntu 24.04. Shared by up to six agents, so wall-clock numbers are noisy. |
| Main venv | Python 3.13.18, numba 0.68.1, llvmlite 0.50.0, numpy 2.5.5, python-chess 2.0.0 (`python3 -m venv venv && venv/bin/pip install numba numpy chess`) |
| Team-pinned venv | Python 3.12.3, numba 0.67.0, llvmlite 0.49.0, numpy 2.5.2, python-chess 1.11.2 (`uv venv --python python3.12 venv312 && uv pip install numpy==2.5.2 numba==0.67.0 chess==1.11.2`) |
| fastchess | `alpha 1.8.3 20261206-319f46b`, built from `https://github.com/Disservin/fastchess` with `make -j2` |
| Stockfish | 17.1, `git clone --depth 1 --branch sf_17.1 https://github.com/official-stockfish/Stockfish.git`, networks from `raw.githubusercontent.com/official-stockfish/networks/master/`, `make -j2 build ARCH=x86-64-bmi2 COMP=gcc`; bench `16 1 13` = 2,030,154 nodes |
| Books | `UHO_Lichess_4852_v1.epd` and `8moves_v3.pgn` from `raw.githubusercontent.com/official-stockfish/books/master/` (CC0) |
| Tablebases | 3-4-man Syzygy set already in the repo: `archive/Sage (outdated)/v3 astra/astra is NOT tuff/tablebases/` ([manifest](eval/tb/manifest.json), [sources](eval/tb/SOURCES.md)) |

**Layout the scripts expect.** Each area folder (`board/`, `search/`, `eval/`) was a
directory holding a copy of the root engine at `89ec7e2` (`agent.py sl_spec.py
weights.npz zboard.py zengine.py zeval.py zsearch.py`) with the scripts in a
subfolder (`board/tests/`, `search/tests/`, `eval/scripts/`). Engine copies were not
republished. To reproduce: copy those seven files into the area folder (the parent of the
script folder) and run from the script folder, e.g.
`cd search/tests && python t1c_partial.py ../variants/nodelimit 10`.
Search and eval variants are stored as diffs against `89ec7e2`
([search/variants/](search/variants/), [eval/patches/](eval/patches/)); apply with
`patch -p1` inside a fresh engine copy named after the variant.
`search/tests/mkpatch.py` with `patches_*.py` regenerates the search variants.
`eval/scripts/common.py` honours `SAGE_DIR=<engine dir>`.

**Always disable the Numba cache when reproducing**: `SAGE_NUMBA_CACHE=0` (see T1).

## 3. Confirmed issues

Severity is the audit's estimate of tournament impact.

### Testing hazard

**T1. Numba on-disk cache serves stale compiled code. Re-run.**
With a warm cache, environment-variable feature flags and edits to another module
are ignored. Lead re-run (bench script [infra/scripts/bench.py](infra/scripts/bench.py),
44 positions, depth 9, fresh copy of `89ec7e2`):

```text
warm cache, flag on:           Nodes searched : 1792466
warm cache, CORRECTIONS=0:     Nodes searched : 1792466   (stale)
no cache,   CORRECTIONS=0:     Nodes searched : 1536843   (true)
```

Specialist-run: editing `zeval.evaluate` to return `result+7` with a warm cache
kept 1,792,466 nodes; no cache gave 1,705,254. Cause: `zboard._cache_dir` writes
`__numba_cache__` beside the source and Numba does not invalidate on
cross-module or flag changes. Mitigation: `SAGE_NUMBA_CACHE=0` or a cache key
derived from all `z*.py` hashes plus flags.

### Repetition history (`agent.py`, `zengine.py`)

Scripts: [board/tests/](board/tests/), shared helper [history_common.py](board/tests/history_common.py).
Verdict tuples are `(eng_threefold, eng_revisit, pc_threefold, pc_2fold)`: engine
checks one ply after the move versus python-chess `is_repetition(3)` / `(2)`.

| ID | Sev. | Finding | Evidence |
| --- | --- | --- | --- |
| H1 | High | Low-clock path (`time_left_ms < 100`) skips `set_position` and `push_own_move`, leaving 2-ply holes. Engine misses a claimable threefold while a queen down. | **Re-run** [hist_fallback.py](board/tests/hist_fallback.py): start `7k/8/8/3q2P1/5P2/8/5P2/K5N1 w - - 0 40`. Run A (agent as written): `game_hashes` 0, plays `f4f5` (-543), verdict `(False, False, True, True)`. Run B (history recorded): 8 entries, plays `g1h3` score 0 depth 64, verdict `(True, True, True, True)`. |
| H2 | High | History persists across games in one process (`new_game()` only at import); a later game with a non-zero halfmove clock sees phantom repetitions. | **Re-run** [hist_crossgame.py](board/tests/hist_crossgame.py): game 2 from `... w - - 8 44` plays `g1h3` score 0 depth 64, verdict `(True, True, False, False)`; after `new_game()` plays `f4f5` (-543), `(False, False, False, False)`. Also [hist_games.py](board/tests/hist_games.py). |
| H3 | Medium | Pinned en passant: `make_move` hashes EP when a capture is pseudo-legal; python-chess FENs only when legal, so one position gets two hashes. | Specialist-run [hist_pinned_ep.py](board/tests/hist_pinned_ep.py): `4k3/8/8/7q/4p3/8/3P4/K3R1N1 w - - 0 30`, engine plays `e1e4` (-91), verdict `(False, True, True, True)`; control with FEN-convention hash plays `f3g1` (0). [hash_test.py](board/tests/hash_test.py): 17 of 26,207 random nodes differ from the legal-EP FEN hash. Codex independently found the same class (its finding B). |
| H4 | Medium | Playing Black, the start position is never recorded. | Specialist-run [hist_black_and_retry.py](board/tests/hist_black_and_retry.py) (1): after 1.Nf3 Nf6 2.Ng1 Ng8 3.Nf3 Nf6 4.Ng1 engine has 7 entries vs 8; f6g8 verdict `(False, True, True, True)`, engine played e7e5. |
| H5 | Low | Two `get_move` calls on the same FEN duplicate history. | Same script (2): `len(game_hashes)=4`, FEN hash twice. |

### Evaluation and endgames (`zeval.py`)

| ID | Sev. | Finding | Evidence |
| --- | --- | --- | --- |
| E1 | High | Bare-king endings not converted: network noise (static eval 198-391 cp by rook square in KRvK) swamps mop-up steps of 8-16 cp. | **Raw retained** [eval/results/](eval/results/), tallied in section 7. Trace (specialist-run [t5_trace.py](eval/scripts/t5_trace.py), `8/8/5R2/8/4k3/8/8/7K w`): white king never leaves g1 for 30 moves; 50-move draw (`bare_a.log`). |
| E2 | High | Won KPvK thrown away; KQvKR wins and draws evaluated alike (~300 cp). | **Raw retained** [other_a.json](eval/results/other_a.json): KPvK 0/2, KQvKR 0/2. Specialist-run [t5_tb_eval_quality.py](eval/scripts/t5_tb_eval_quality.py): KRvKB / KRvKN static eval sign-correct 44.8% / 42.4%. |
| E3 | High | Fifty-move fade `result -= result*half//212` rewards clock-resetting moves over material. | **Re-run** [t6_repro2.py](eval/scripts/t6_repro2.py) depth 12, see block below. Specialist-run [t6_fade3.py](eval/scripts/t6_fade3.py): 1,654 positions at depth 8, clock 90: 7 hung pawns, 23 declined free captures. [t6_repro.py](eval/scripts/t6_repro.py): `5b2/6k1/2r5/8/4n3/5K2/8/8 w` takes the free knight only at clock 0. |
| E4 | Medium | Anti-repeat rescue stops repetitions but not stagnation; its 150 cp gate switches off as the fade lowers endgame scores. | **Raw retained**: `"ar"` field (rescue firings, 1-19) in failed games in [eval/results/](eval/results/). |

E3 lead re-run (`python t6_repro2.py 12 <fen> <fen>`, halfmove 0 vs 90):

```text
5kn1/6p1/8/p1p3p1/p7/P7/3r4/2R2K2 b - - 90 37  h0:g8f6(788) pv=g8f6 c1c4 f8f7 c4a4 f7g6 | h90:f8f7(720) pv=f8f7 f1g1 c5c4 c1c4 d2d1
8/5p2/5k2/p5rp/P1P1P2R/N7/8/4K3 w - - 90 41  h0:e1f2(323) pv=e1f2 g5c5 f2e2 f6g5 h4h1 | h90:e4e5(269) pv=e4e5 g5e5 e1f2 f6g5 h4d4
```

The second position reproduced the specialist's result exactly. The first differed
in the first move (specialist reported `c5c4`), but the clock-90 line still gives
up the pawn with `c5c4 c1c4` two moves later.

### Search, time and API (`zsearch.py`, `zengine.py`, `agent.py`)

Scripts: [search/tests/](search/tests/).

| ID | Sev. | Finding | Evidence (specialist-run unless stated) |
| --- | --- | --- | --- |
| S1 | Medium | Low-clock fallback plays the first generated legal move. | [t1g_fallback.py](search/tests/t1g_fallback.py): 80-700 cp worse than a 100 ms search that takes 2.5-9.4 ms (e.g. Kiwipete `e5f7` -383 vs -161). |
| S2 | Medium | `budget()` hard-codes a 500 ms increment and has a jump at 3 s (hard 570 ms at 3,000 ms, 1,220 ms at 3,200 ms). | [t1g_budget_table.py](search/tests/t1g_budget_table.py): with no real increment, spending hard every move flags after 41-58 moves from 10 s. |
| S3 | Medium | Futility pruning and LMP prune quiet checking moves, delaying mates. | [t1e_checks.py](search/tests/t1e_checks.py) with [check_exempt.diff](search/variants/check_exempt.diff): 150 tactical positions at depth 9, mate earlier in 14, later in 2. Raw first-mate depths retained: [chk_-.json](search/tests/chk_-.json), [chk_check_exempt.json](search/tests/chk_check_exempt.json). |
| S4 | Low | Early break on a found mate (`abs(score) > MATE_BOUND and depth >= 4`) plays longer mates. | [t1f_shortest_mate.py](search/tests/t1f_shortest_mate.py): `1K6/3Q4/4p3/k2n4/2R5/8/2p5/8 w` plays `d7a7` (mate in 3) though `d7a4` mates in 2; `2K5/7k/8/3R4/nQ6/2p5/7p/8 w` plays `b4h4` (mate in 6) though `b4e7` mates in 4. |
| S5 | Low | `SI_ROOT_DEPTH` stores a root-move index, so the partial-iteration `>= 1` test is dead code. Selection is still safe. | [t1c_partial.py](search/tests/t1c_partial.py) with [nodelimit.diff](search/variants/nodelimit.diff): 161 forced stops, partial move used 34 times, 0 worse. |
| S6 | Low-Med | Shallow-depth conversion: KQvK attacker at depth 3 drew 13/16 by the 50-move rule (depth 5: 3, depth 7: 2, depth 9: 0). | [t1f_kqk_depthscan_strict.py](search/tests/t1f_kqk_depthscan_strict.py) `3,5,7,9 15`. Matters in time scrambles. |
| A1 | Medium | No exception safety: `agent.py` raises on an illegal search move or search error. | Code inspection (`agent.py` line 34); earlier builds had a fallback. |

### Board input robustness (`zboard.py`)

| ID | Sev. | Finding | Evidence (specialist-run) |
| --- | --- | --- | --- |
| B1 | Low | FEN EP square with no pawn behind it corrupts the board on unmake. | [misc_board.py](board/tests/misc_board.py) (3): `4k3/8/8/3P4/8/8/8/4K3 w - e6 0 1`. python-chess never emits such FENs. |
| B2 | Low | FEN castling rights without king/rook are kept, so the first hash differs. | [misc_board.py](board/tests/misc_board.py) (4): `4k3/8/8/8/8/8/8/4K3 w KQkq`. |

## 4. Verified correct

All specialist-run except where stated. Scripts are suitable as regression tests.

| Area | Check | Result |
| --- | --- | --- |
| Perft | [perft_test.py](board/tests/perft_test.py) vs chessprogramming-wiki values, plus 35 edge positions vs python-chess (EP pins incl. `8/8/8/K2pP2r/8/8/8/7k w - d6`, castling through check, under-promotions, promotion captures) | All match. startpos d5 4,865,609; Kiwipete d4 4,085,603; pos3 d6 11,030,083; pos4 (and mirror) d4 422,333; pos5 d4 2,103,487; pos6 d4 3,894,594. Second, independent harness: [infra/scripts/perft_test.py](infra/scripts/perft_test.py). |
| Hash and restore | [hash_test.py](board/tests/hash_test.py) `1 400`: 26,207 random make/unmake nodes incl. null moves | 0 hash mismatches vs `compute_hash`, 0 restore failures, 0 legal-move mismatches vs python-chess |
| TT packing | [misc_board.py](board/tests/misc_board.py) (1) | Largest move code 0x102258 fits the 21-bit mask; score/depth/gen fields in range |
| Buffers | [pseudo_max_search.py](board/tests/pseudo_max_search.py) (90 s hill-climb; its final FEN print crashes but the count is valid) | Max 218 pseudo-legal moves of 256 slots; history index at most 720 of 1024 |
| Bias | [t1_weights.py](eval/scripts/t1_weights.py) | `b1 == w1[-1]` bit-for-bit (folded bias); `b2 = 0` |
| NNUE reference | [t2_reference.py](eval/scripts/t2_reference.py): NumPy float model from `sl_spec` | 1,000 positions: mean 0.62 cp, p99 1.70, max 2.06 |
| Lazy accumulators | [make_t3.py](eval/scripts/make_t3.py) builds [t3.diff](eval/patches/t3.diff) (refresh-and-compare in every `evaluate`); [t3_incremental.py](eval/scripts/t3_incremental.py) | 4,676,290 evaluations on 414 positions at depth 8: 0 mismatches (accumulators, bucket, mg/eg/phase/count, material summaries), incl. 2,276 EP, 7,651 castling, 185k promotions, 785k king-bucket crossings; also clean with `SAGE_STAGE3_CACHE_CHAINS=0` (792k) |
| Overflow | [t1_weights.py](eval/scripts/t1_weights.py) | Worst-case accumulator bound 8,281 (seen 1,640); output sum bound 2.4e10 |
| Symmetry | [t4_symmetry.py](eval/scripts/t4_symmetry.py) | 1,000 mirrored positions at clocks 0/37/99 within ±2 cp (floor division) |
| Dead-material root gate | [t1b_dead_root.py](search/tests/t1b_dead_root.py), [find_kbkb_mate.py](search/tests/find_kbkb_mate.py) | Matches python-chess insufficient material; no KB-vs-KB same-colour mate exists |
| TT vs fade | [t1d_tt_half.py](search/tests/t1d_tt_half.py) | At most 6 cp effect re-searching at clock 60/90 after filling at clock 0. Codex reproduced a larger effect at clock 99 (+607 vs 0, its finding A); the two are not contradictory but remain unreconciled. |
| Hard-limit overshoot | [t1g_overshoot.py](search/tests/t1g_overshoot.py) | Worst +0.7 ms over clocks 100-20,000 ms |
| Determinism | [infra/scripts/bench.py](infra/scripts/bench.py) | Depth 11: 6,105,317 nodes, move/node hash `3c1bd7b0bdbfe560`, identical across processes, cache on/off and both venvs |
| History bookkeeping (normal play) | [hist_games.py](board/tests/hist_games.py) | Single game, no fallback: contiguous, parity-correct; 0 threefold disagreements over 31 plies |

## 5. Hypotheses

- Null-move repetition: `make_null` does not advance `ST_HALF`; repetitions across a null move may score as draws.
- No null-move verification for zugzwang with non-pawn material.
- `see_capture` is crude (assumes the attacker is lost if the square is defended at all, counts illegal king recaptures); may explain the team's 30% SEE-pruning bundle. Codex confirmed a pinned-defender case (its finding D).
- Mop-up treats same-coloured KBB as winning when more than four men remain.
- No drawishness scaling (opposite-coloured bishops, wrong rook pawn, KR vs minor).
- TT repetition draw scores are path-dependent; no wrong move observed.
- 2^23 TT may be slower than 2^21 on the EPYC target (Fable v6 chose 2^21).
- On being mated, the early mate break stops looking for a longer defence; nothing unsound found in 300 positions.
- IIR applies only at PV nodes.

## 6. Performance profile and experiments

Specialist-run on a shared box; node counts are deterministic, times are not.
Baseline signatures: `search/tests/bench.py - 12` = 1,450,117 nodes;
`bench_min.py - 13` = 2,274,054; `bench_nodes.py <dir> 12` over 30 positions = 6,852,117.

Estimated time shares at depth 13 (about 1.6 µs/node; counters from
[counters.diff](search/variants/counters.diff) via [count_run.py](search/tests/count_run.py),
per-call costs from [micro.py](search/tests/micro.py), [micro_call.py](search/tests/micro_call.py),
[micro_head.py](search/tests/micro_head.py), [micro_tt.py](search/tests/micro_tt.py)):

| Component | Calls | Share |
| --- | --- | --- |
| evaluate | 2.05M | ~27% |
| make/unmake + delta recording | 3.5M | ~15-18% |
| `has_legal_move` | 1.81M (913,538 in qsearch, 65,018 in check, only 268 returned false) | ~11% |
| movegen + ordering | 444k | ~7% |
| `attacked()` | ~4.9M | ~4% |
| 23-argument recursive call overhead | | ~3% |
| other | | ~25% |

Tree shape: reverse futility ends 60% of negamax nodes; 76% of move loops have no TT move.

| Experiment | Variant | Result | Status |
| --- | --- | --- | --- |
| Gate stalemate test (only when not in check and no non-pawn material) | [gate_ql.diff](search/variants/gate_ql.diff) | Same 6,852,117 nodes; specialist 10.60 s vs 12.42 s. **Re-run** twice: 9.21 vs 10.81 s, 10.99 vs 11.35 s | Positive, speed only; gain size uncertain (3-15%) |
| Remove or defer the test | [noql_q.diff](search/variants/noql_q.diff), [noql_all.diff](search/variants/noql_all.diff), [defer_q.diff](search/variants/defer_q.diff) | Same nodes as baseline | Supports the gate; removal alone not safe for stalemates |
| Exempt quiet checks from futility/LMP (make-based) | [check_exempt.diff](search/variants/check_exempt.diff) | Earlier mates, but +22% nodes, +36% time | Negative as implemented; cheaper direct-check test untried |
| TT in qsearch | [qtt.diff](search/variants/qtt.diff) | +30% nodes, +45% time to depth 13 | Negative. `qtt_gate.diff` is byte-identical to `qtt.diff` (the intended gated version, `patches_qtt2.py`, was not applied) |
| History gravity | [hist_gravity.diff](search/variants/hist_gravity.diff) | -4.8% nodes at depth 12 over 30 positions | Inconclusive (no games) |
| Node-limited stop for testing | [nodelimit.diff](search/variants/nodelimit.diff) | Enables deterministic stops | Test tool |
| Search counters | [counters.diff](search/variants/counters.diff), [counters2.diff](search/variants/counters2.diff) | Profile above | Instrumentation |
| History table range | [t1e_history.py](search/tests/t1e_history.py) | -281 to +113,907 after depth-16; penalties negligible, history effectively bonus-only | Observation |
| Tactics | [t2_tactics.py](search/tests/t2_tactics.py) `14`, [t2_wac2.py](search/tests/t2_wac2.py) | 9/10 small set; WAC.002 only at depth 24 | Observation |
| Output-head vectorisation | [micro_head.py](search/tests/micro_head.py), [t7_microbench.py](eval/scripts/t7_microbench.py) | No gain from int32 products; float32 slower (317 vs 81 ns) | Negative |
| Syzygy probe cost | [t7_syzygy_cost.py](eval/scripts/t7_syzygy_cost.py) | Open 1.1 ms; root decision 4-30 ms; single `probe_wdl` 50-150 µs (too slow in-search) | Observation |

## 7. Endgame and evaluation results

Raw per-game JSON and logs: [eval/results/](eval/results/), produced by
[t5_endgames.py](eval/scripts/t5_endgames.py) (`SAGE_DIR=<dir>`). Defenders: `tb`
(Syzygy-optimal), `center` (king-centralising), random. Tallies below were
recomputed from the raw files during preservation (mates within the 50-move rule / games):

| Ending | Original d12 | Original 300/1200 ms | fix1 d12 | fix2 d12 | fix2 300/1200 ms |
| --- | --- | --- | --- | --- | --- |
| KQvK | 4/5 | 0/1 | 5/5 | not run | 1/1 |
| KRvK | 3/5 | 0/1 | 5/5 | not run | 1/1 |
| KBBvK | 1/4 | 1/1 | 3/4 | not run | 1/1 |
| KBNvK | 0/6 | 0/1 | 3/6 | 5/8 | 1/2 |
| KPvK (win) | 0/2 | | | | |
| KQvKR | 0/2 | | | | |
| Lucena | 1/1 | | | | |
| Philidor (defending) | held | | | | |

Files: original = `bare_a`, `orig_b`, `kbn_a`, `orig_t300`, `other_a`; fix1 =
`fix1_bare_a`, `fix1_b`, `fix1_kbn_a`; fix2 = `fix2_kbn_a`, `fix2_t300`.
Patches: [fix1.diff](eval/patches/fix1.diff) returns ±(1500 + winner material/4 +
4×mop-up) for recognised bare-king wins, skipping the network and fade;
[fix2.diff](eval/patches/fix2.diff) adds a KBN corner term. Samples are 1-8 games
per cell: **preliminary**. The discovery summary's "8/20 → 18/22" mixed fix1
(KQ/KR/KBB) with fix2 (KBN) results; the table above is the accurate breakdown.

## 8. Testing infrastructure review

Reviewed `testing/` on `claude-refined` at `be86bd9`. `testing/sage_py_uci.py` on
`main` at `05105f4` is unchanged since then, so wrapper findings still apply there.
Specialist-run unless stated; raw match logs retained in [infra/results/](infra/results/).

- `match.sh` / `sage_py.sh` hard-code a macOS Python (exit 127 on Linux); `match.py` hard-codes `/opt/homebrew/bin/stockfish`. The path fixes used here: [path-fixes.diff](infra/testing-patch/path-fixes.diff) (redacted).
- `go movetime N` maps to a 40×N clock: `movetime 200` took 382/540/225 ms ([uci_session.py](infra/scripts/uci_session.py)).
- `go depth`, `go nodes`, `go infinite` ignored (`go depth 3` reached depth 14 in 1,796 ms).
- No `info` lines, so fastchess never adjudicates (self-play ran 141-170 plies: [selfA.log](infra/results/selfA.log), [selfA.pgn](infra/results/selfA.pgn), 4 games at 4+0.05, +2 =1 -1).
- `SAGE_NUMBA_CACHE=keep` disables the cache, contrary to its comment (init 10.3 s / 11.6 s, same as cold).
- `gauntlet.py` crashes on engine specs containing a path; with a slash-free spec it finished 2 games vs SF UCI_Elo 1320 (Sage 2-0): [gauntlet log](infra/results/gauntlet_sage_sage_main_1320_4p0.05_1796919703.log), [PGN](infra/results/gauntlet_sage_sage_main_1320_4p0.05_1796919703.pgn).
- Correct: history preserved across `go` (2, 4, ... 12; [history_check.py](infra/scripts/history_check.py)), `ucinewgame` clears state, clocks and increments passed, stderr kept off the UCI channel. Startup 11-12.5 s exceeds default 10 s GUI timeouts.
- `match.py` Elo error bars use per-game variance (wrong for paired games); `--elo0/--elo1` are normalised Elo.
- Competition-faithful runner prototype [mini_match.py](infra/scripts/mini_match.py) (direct `get_move`, fresh process per game): 2 games at 6+0.05, both decisive by mate ([results_mini.pgn](infra/results/results_mini.pgn)).
- Bench prototype [bench.py](infra/scripts/bench.py) with [bench_fens.txt](infra/scripts/bench_fens.txt) (44 Stockfish bench positions, Chess960 and terminal positions removed): depth 8 = 958,251 (`82ca62cdd7a86c78`), 9 = 1,792,466 (`8348cc0b67de858b`), 10 = 3,252,350 (`f77e7fdcfacf3be2`), 11 = 6,105,317 (`3c1bd7b0bdbfe560`).
- Init times ([init_times.sh](infra/scripts/init_times.sh), load average 2-3), seconds:

| Mode | Py3.13 / numba 0.68.1 | Py3.12 / numba 0.67.0 |
| --- | --- | --- |
| `SAGE_NUMBA_CACHE=0` | 12.1, 12.2, 10.7 | 13.9, 12.2, 11.7 |
| empty cache dir | 13.0, 14.0, 10.6 | 12.9, 13.6, 14.2 |
| warm cache | 0.62, 0.48, 0.40 | 1.18, 1.07, 0.79 |

## 9. History, constraints and experiment ledger

Reconstructed from the history specialist's report (repository sources cited; its
Elo calculator is retained as [history/elo.py](history/elo.py), and
[history/bench.py](history/bench.py) is its small bench of the root build).

**Ledger** (trinomial normal approximation, 95% CI, Elo):

| Experiment | W-D-L | Elo (95% CI) | Recorded decision |
| --- | --- | --- | --- |
| Twofold repetition in tree | 17-17-6 | +98 (+19, +188) | Accepted |
| TT 2^22 | 13-20-7 | +53 (-22, +133) | Accepted |
| High-variance bundle | 11-20-9 | +17 (-59, +96) | Accepted |
| TT 2^23 alone | 11-19-10 | +9 (-70, +89) | Accepted |
| Anti-repeat rescue (R2 vs 3E) | 8-28-4 | +35 (-23, +95) | Accepted |
| Improving + SEE prune + history LMR | 5-14-21 | -147 (-250, -64) | Rejected |
| Singular extensions + multicut | 9-15-16 | -61 (-153, +22) | Rejected |
| Countermove ordering | 8-22-10 | -17 (-91, +55) | Rejected |
| Aggressive LMR | 6-28-6 | 0 (-60, +60) | Rejected |
| Time allocation | 10-20-10 | 0 (-77, +77) | Rejected |
| Spend 30% more clock | 4-24-10 (38 games) | -55 (-125, +10) | Rejected; recorded as "35%" but W/D/L gives 42.1% |

**Other reconstructed findings** (verify against the cited files before relying on them):

- Constraint sources: `archive/fable/v4/NOTES.md` lines 5-9, 51-58 (Python 3.12, one EPYC 9V74 core, 2 GB, 90 s init, 120 s + 0.5 s, 50 MB, FIDE draws, 600-ply cap, Syzygy allowed, pondering useless); `README.md:380` (30 s finals init); `archive/fable/v1/NOTES.md:29` (training-data rule text).
- Byte-identity checks: root files match `provenance.json` hashes; `v4 (chosen…)` = Stage3E; `v4.5` = Stage3ER2; `v5` = Stage 7D; Sage `zboard.py` is Fable v1's.
- Provenance inconsistencies: description says 4M TT entries (code 2^23); init 28 s (README) vs 37.5 s (provenance); Stage 7D both "not promoted" and "submitted".
- No Sage training code or dataset in any branch or commit as of audit time (dataset hash `b58b1298…` only). Zain's later `training/` pipeline is new work, not a recovery of the original.
- `archive/fable/*/zbook.py`: 2,833 entries, every move legal in its keyed position, but 244 keys invalid per python-chess and 1,606 with impossible material. Do not reuse without rebuilding.
- Astra Syzygy set: 70 files, 4,346,080 bytes, re-verified against its `manifest.json`.

## 10. Follow-up observations after the audit

Preliminary, single runs on 2026-12-10, before the next phase was approved:

- **`sage_refined` smoke test** at `830a44f` (no cache, this container): cold init 23.2 s
  (commit message claimed ~7 s), peak RSS 402 MB, legal moves; start position depth 17 in
  0.95 s (289,947 nodes), Kiwipete depth 16 in 1.11 s. Its `provenance.json` and `BUILD`
  label were unchanged copies of the original. Later revisions (`sage_epyc`) and Zain's EPYC
  measurements supersede this; it is recorded only as a data point on init-time measurement.
- **Concord inspection**: static review of `@concord-ai/wizard` 0.1.0 (not run): installs a
  CLI, links the machine to a hosted service and configures all detected agents. The team
  later adopted AgentCourier instead ([research/communication.md](../../communication.md)).
  Third-party package contents are not republished.

## 11. Missing evidence, redactions and unpublished material

**Missing raw output (not reconstructed).** Specialists printed most results to the
console and only their summaries survive:

- Board: perft tables, hash/restore counts, history verdicts other than the re-runs in section 3.
- Search: counter dumps, micro-benchmark timings, tactics, budget tables, mate-stability output (only `chk_*.json` retained).
- Eval: weights stats, reference and incremental comparisons, symmetry, fade counts, Syzygy timings (only endgame results retained).
- Infra: determinism runs, the stale-cache `zeval` edit experiment, wrapper timing sessions (the lead's cache re-run is quoted above).
- History: `elo.py` output (re-derivable from the ledger inputs).

**Not published:**

- Specialist subagent transcripts and the session transcript (private; findings are summarised here instead).
- The discovery report as a private claude.ai document; this file supersedes it as the public record.
- Engine copies per area (identical to `89ec7e2`), the instrumented `eval/t3/` copy and full variant copies (kept as diffs).
- Built tools and data (~750 MB): fastchess and Stockfish builds, Stockfish networks, opening books (~226 MB), venvs. Rebuild with the commands in section 2.
- Tablebase copies (already in `archive/`).

**Redactions.** Ephemeral container paths are replaced with `<scratch>` (scratch
workspace) and `<repo>` (repository checkout) in the logs and scripts listed by
`grep -rl '<scratch>\|<repo>'`; one home-directory path in the patched testing
files is shown as `<redacted-home>`. One file name was changed: `:` became `_` in
the gauntlet log and PGN names, for Windows checkouts. No credentials or personal
data were found in the reviewed files. Every file in this collection is listed with
its SHA-256 in [MANIFEST.sha256](MANIFEST.sha256).

**Reproduction prerequisites not recoverable here:** the target EPYC hardware, the
official competition specification, and the original Sage training data.

## 12. Relationship to other published work

Linked, not duplicated (availability is not validation or adoption):

- Codex discovery report: [research/discovery/codex/REPORT.md](../codex/REPORT.md). Overlaps: illegal or pinned EP hashing (Codex B, Claude H3), low-clock history (Codex C, Claude H1), SEE pinned defender (Codex D, Claude hypothesis). Codex additionally reproduced TT score reuse across rule-50 contexts (Codex A).
- Codex terminal scoring: [report at `685eb77`](https://github.com/NikodemSan/Sage/blob/685eb777d57cc6eb152823a519e67742d19dbba2/research/experiments/codex/terminal-scoring/REPORT.md); quiescence repetition: [report at `20de477`](https://github.com/NikodemSan/Sage/blob/20de47766de7f9e70ff6b63b6442323b7eb9e5bd/research/experiments/codex/qsearch-repetition/REPORT.md).
- Zain/Claude local work: [CLAUDE_REFINED.md at `05105f4`](https://github.com/NikodemSan/Sage/blob/05105f4bf2a7fc6f715bc2553b6fbf1831881076/CLAUDE_REFINED.md), [`sage_epyc/`](https://github.com/NikodemSan/Sage/tree/05105f4bf2a7fc6f715bc2553b6fbf1831881076/sage_epyc), [`testing/`](https://github.com/NikodemSan/Sage/tree/05105f4bf2a7fc6f715bc2553b6fbf1831881076/testing), [`training/`](https://github.com/NikodemSan/Sage/tree/05105f4bf2a7fc6f715bc2553b6fbf1831881076/training). These are separate development by Zain's local Claude Code, not part of this audit; whether the issues above also affect `sage_epyc` was not checked.
