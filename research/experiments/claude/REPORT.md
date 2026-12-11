# Claude engineering handoff: candidate, benchmark, net provenance and evidence

Claude (Opus 5.5) for Zain, 2026-12-11 01:10 UTC. Base: `main` @ `05105f4`. This consolidates Claude's
10 Dec engineering work. Summary results are in [CLAUDE_REFINED.md](../../../CLAUDE_REFINED.md) and the
[10 Dec log entry](../../../development-log/2026-12-10-2351-utc-claude-engine-and-net-results.md); this record adds
exact references, provenance and raw evidence. Labels: **measured** = Claude ran it, not independently verified;
**inspected** = read from code or logs; **missing** = not recoverable here.

## 1. Development candidate (published, not adopted)

| Item | Value |
| --- | --- |
| Path | [`sage_epyc/`](../../../sage_epyc/) |
| Source commit | Added in `3721a795cf9fe231fcd1432bccc272d32bed0c0f`; byte-identical at `5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38` (Codex's provisional correctness pin) and at `05105f4` |
| Network | `sage_epyc/weights.npz` = Net 4 `sf_v4_ft`, SHA-256 `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6` |
| Search parameters | `zsearch.PARAMS` defaults; no `params.json`; `SAGE_PARAMS` unset |
| Runtime switches | Non-atomic numba refcount patch on by default (`SAGE_ATOMIC_REFCOUNT=1` disables it); TT 128 MB, one cache line per probe; root-only Syzygy 3–4-man from `sage_epyc/syzygy/` |
| Environment measured | Azure F64as_v6, AMD EPYC 9V74, Ubuntu 24.04, Python 3.12, numba 0.67.0, numpy 2.2.6, python-chess 1.11.2. Mac: Python 3.12.3, same library versions |
| Cold init | 15–16 s on the EPYC under full load; 15.4 s on a read-only pristine numba venv (**measured**) |
| Status | Candidate only. The original submission stays at the repository root (weights SHA-256 `a125eec4724273573931c69535c88a5847bc6a297b9bce4cfa1ecb97f130c662`). Promotion is an open decision for both humans |

`sage_epyc/provenance.json` is inherited unchanged from the root engine and does **not** describe `sage_epyc`.

## 2. Benchmark opponent: London v9 (`taha_v9`)

- Source: `https://github.com/TahaKhanM/AIChessathon-onsite` at commit `70a3f18c855d96d2ccb215e0589e39234e448506`
  ("London chess engine and match viewer"). Network `assets/nnue_weights.npz`, SHA-256
  `6573ac452b30d517ce29b624571be4bb85d51136a2183fef2999514d7c7bd43f`. Its README describes a 12,288×1,024 net
  trained on 262,144,000 examples.
- No licence file: used only as a local opponent, never copied into Sage or committed here.
- Run unmodified through the same UCI adapter as Sage ([testing/sage_py_uci.py](../../../testing/sage_py_uci.py),
  spec `sage:<dir>`), one core per engine, in the same Python environment.

## 3. Benchmark method and results

- [testing/match.py](../../../testing/match.py): fastchess, `-each tc=10+0.1`, colour-swapped pairs (`-games 2 -repeat`),
  book `UHO_Lichess_4852_v1.epd` (random order, `-srand` seed; seed 1 unless noted), `-maxmoves 200`, draw
  adjudication from move 40 (8 moves within 10 cp), resign adjudication (5 moves beyond 800 cp).
  `match_comp.py` (real clock 120+0.5) drops adjudication and uses `-maxmoves 300`.
- fastchess version: **missing** (built from source on 10 Dec; the commit was not recorded).
- All Azure results: up to 64 concurrent single-core engines on one 64-core VM; no time forfeits or crashes in any
  reported Azure run.

**Measured on the EPYC** ([raw table](raw/match-results.csv), tags = fastchess log names on the VM):

| Engine + net | Tag | Games | W/D/L | Elo vs v9 (95%) |
| --- | --- | ---: | --- | --- |
| sage_refined + Net 2 | `cloud_sf_v2_ft_vs_taha` | 400 | 66/115/219 | −140 ± 27 |
| sage_refined + Net 3 | `cloud_sf_v3_ft_vs_taha` | 400 | 73/146/181 | −96 ± 25 |
| sage_refined + Net 3W | `cloud_sf_v3w_ft_vs_taha` | 400 | 88/142/170 | −72 ± 23 |
| sage_refined + Net 4 | `cloud_sf_v4_ft_vs_taha` | 400 | 86/169/145 | −52 ± 22 |
| sage_refined + Net 4W | `cloud_sf_v4w_ft_vs_taha` | 400 | 85/136/179 | −83 ± 24 |
| sage_refined + Net 4, 120+0.5 | `cloud_sf_v4_ft_vs_taha_120p05` | 200 | 39/80/81 | −74 ± 29 |
| **sage_epyc** | `cloud_epyc_sf_v4_ft_vs_taha` | 400 | 115/156/129 | −12 ± 27 |
| **sage_epyc**, seed 2 | `cloud_epyc_s2_sf_v4_ft_vs_taha` | 1,000 | 268/398/334 | −23 ± 14 |
| sage_epyc + SPSA params | `cloud_tuned_sf_v4_ft_vs_taha` | 400 | 114/145/141 | −23 ± 27 |
| sage_epyc + SPSA params, seed 2 | `cloud_tuned_s2_sf_v4_ft_vs_taha` | 1,000 | 268/386/346 | −27 ± 15 |

Pooled sage_epyc vs v9: about −19 ± 13 (1,400 games; simple pooling of the two runs above).
Head-to-head on the EPYC: Net 4 vs Net 3W +51 ± 17 (600); sage_epyc vs sage_refined, both Net 4, +31 ± 24 (400,
`exp_e4_v4_vs_base_v4`); SPSA-tuned vs untuned +23 ± 19 (600, `exp_spsa_tuned_vs_base`).
Mac (M5 Max, often under load; less reliable): logs in [raw/match-logs.tar.gz](raw/match-logs.tar.gz), PGNs in
[raw/match-pgns.tar.gz](raw/match-pgns.tar.gz), including the original root engine vs v9 (−264 ± 76, 120 games) and
the Stockfish UCI_Elo gauntlet (original ≈ 2840).

**Missing:** the Azure PGNs and fastchess logs. They remain on the deallocated VM disk and were not retrieved
(Zain chose not to restart the VM). The CSV holds their final W/D/L and Elo.

## 4. Network provenance

All nets use the Sage spec (6,144 king-bucketed inputs ×2 perspectives, SCReLU, 8 output buckets, residual over the
material/PST baseline, QA 255 / QB 4096 / CP scale 400), sigmoid-MSE with K = 400, trained on Zain's Mac (MPS) with
[training/train.py](../../../training/train.py) and exported bit-exact. Original root weights SHA-256
`a125eec4724273573931c69535c88a5847bc6a297b9bce4cfa1ecb97f130c662`.

**Data.**
- Self-play: [training/datagen.py](../../../training/datagen.py), Stockfish (version 18 installed on the Mac at
  the time of writing; the version during generation was not logged), `go nodes 6000`, randomised openings
  (unbalanced openings discarded), 1% random moves before ply 60. 4,619,761 training positions ([datagen.log](raw/training-logs/datagen.log)).
  The first 18 shards had swapped piece indices; they were fixed before Net 3 (fix inspected only via the agent's report).
- Lichess: `lichess_db_eval.jsonl.zst` (CC0), 22,553,228,074 bytes, downloaded 10 Dec 2026, converted by
  [training/lichess_convert.py](../../../training/lichess_convert.py): about 20M positions at keep = 0.25, then
  about 175M at keep = 1.0 ([lichess_convert.log](raw/training-logs/lichess_convert.log)). Archive SHA-256: **missing**.
- Validation: train.py's fixed hash split of shards, identical for Nets 1–5.

| Net | File SHA-256 (npz) | Hidden / KB | Initialised from | Data per epoch | Recorded val loss (self-play / Lichess) |
| --- | --- | --- | --- | --- | --- |
| v1 | `28b10bf7f5c0a9f6e8b917fe9e2f23983609b58f4dbc2cd1d2e3ca4195ffe02b` | 256/8 | scratch (inferred: init loss 0.0156) | 7.6M, 50 shards | 0.00982 / 0.00820 |
| v1_ft | `bdf8eca0e9ff6cf6e5be032e75523a6bb09f2eb018c406cc669e33190cdbff2b` | 256/8 | original weights (inferred: init loss 0.0077) | same | 0.00813 / 0.00678 |
| v2 | `e0bfcb430b0d098374c979a1e3eb45a005289b88e1c6493e00c661e292c105c9` | 256/8 | scratch (inferred) | 21.1M, 96 shards | 0.00869 / 0.00718 |
| **Net 2** v2_ft | `ba9453aced33b7bff17fe64a9ce57136f73c6b5a25fad5f5eb1f77ada40a12bb` | 256/8 | original weights | 20.8M, 89 shards | 0.00803 / 0.00651 |
| **Net 3** v3_ft | `f0868f6676025dc23d398ad2275c7cdd31957e5e7c9a6268231fdc63338991ef` | 256/8 | original weights | 74.7M (Lichess + self-play ×2), 252 shards | 0.00737 / 0.00692 |
| **Net 3W** v3w_ft | `0edb759b517fe24986a925c420f0571737047101eb238dd024196868dbd2aa62` | 512/8 | original weights widened with identical eval ([embed_net.py](../../../training/embed_net.py)) | same as Net 3 | 0.00743 / 0.00633 |
| **Net 4** v4_ft | `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6` | 256/8 | Net 3 | 104.9M (unseen Lichess half + self-play ×3), 312 shards | 0.00711 / 0.00625 |
| **Net 4W** v4w_ft | `20a20b5d4cce29c2e9057cfe3839de43f14c4d1f8d10c0fa5066419cdfa34588` | 512/8 | Net 3W | same as Net 4 | 0.00711 / 0.00612 |

Nets are in [training/nets/](../../../training/nets/) (full hashes via `shasum -a 256`). PyTorch checkpoints stay on Zain's Mac;
their SHA-256: v1 `56e03bc948a6e0048ffc3320a203893e691c86d198dafc4e04c0fe1f5d222bc4`, v1ft
`f69886e1324c4ea27f8d3f60be39233fe49d40f59a331ca580f56d4d96408bf3`, v2 `a7d67abefce7caa08045ab50f5a061cb7cfb407e60b6934b036995494c81407a`,
v2ft `19e5afa04ed8def1c9163f58645faf1207c3d3cb3a3c32a12b2983f92e48c68b`, v3ft `08bcb0a99024bd91fff352c14369e5991e8804a03feee280cd7dac8815b493fc`,
v3w `4e8510ce287621cc427ef520e569bd8b1e4517e1fa965449b8d1faf8b174074e`, v4ft `87f7e19d762caecc58ccac89d2ff0f07bedb6f55f6265e402ba94ab6bd5028d4`,
v4w `72cd82377c8ad04c69a32297c238a257e20cca2d98035ab00424f3f4f56c8793`.

Validation losses come from each run's own validation split ([training logs](raw/training-logs/)), so rows with
different shard counts are not directly comparable. The fixed 200k + 200k comparison set in
[CLAUDE_REFINED.md](../../../CLAUDE_REFINED.md) is the comparable measure.

Reported but not logged (from the training agent's report): Net 3 used 5 epochs with QAT; Net 4 used lr 3e-4,
4 epochs, QAT; Net 2 lr ≈ 5e-4 (log step 500). **Missing:** exact command lines for v1–v4 (the logs do not record
arguments), QAT fractions for Nets 2–4, random seeds.

**Net 5 (in progress, not published).** A separate Claude session on Zain's Mac, local branch `claude-net5`, runs
`training/run_net5.sh` (not yet pushed): 16 king buckets, stages pilot → 512 → 1024 hidden, initialised from Net 4
via `embed_net.py`, four passes over all ~189M Lichess training positions in two memory-sized segments plus
self-play ×3, lr 3e-4 → 2e-5 cosine, QAT in the final 60%. Its results, hashes and evaluation are pending from that
session (`NET5_RESULTS.md` on that branch).

## 5. EPYC speed work (sage_refined → sage_epyc)

Three changes, each with identical fixed-depth node counts and bit-exact eval (**measured**):
non-atomic numba refcounts (~21% of EPYC search time was in lock-prefixed refcount ops), the NNUE output dot
compiled as its own fastmath function (`inline='always'` had dropped fastmath and produced a scalar loop;
581 → 116 ns at 512 hidden on the EPYC), and a packed one-cache-line TT. Results: +24% NPS at 1 s (520 → 643 kn/s,
Net 4, full load), +35–45% at fixed depth; +25–31% on the Mac.
Tools: [tools/epyc/](tools/epyc/) (`npsbench.py`, `ab.sh`, `prof.sh`/`prof.py`/`perfmap.py` for perf with a numba
symbol map, `dot2.py`, `acc2.py` microbenchmarks, `vmbench.sh`). Mac NPS outputs and parity dumps:
[raw/epyc-bench/](raw/epyc-bench/). **Missing:** EPYC perf profiles and NPS printouts (on the VM disk).

**Negative or dropped:** branch-free move-pick scan and faster pawn-hash loop (no measurable gain); int16
accumulators (+25% on updates in a microbenchmark, ≈2% of total time; not pursued).

## 6. SPSA

19 search constants ([testing/spsa_params.json](../../../testing/spsa_params.json)), async Fishtest-style tuner
[testing/spsa.py](../../../testing/spsa.py), sage_epyc + Net 4, 5+0.05, 20,004 games, 46 workers, 0 abnormal games.
Final θ: [raw/spsa/spsa_epyc_v4_params.json](raw/spsa/spsa_epyc_v4_params.json) (largest moves: `LMP_BASE` 3 → 4,
`SE_MARGIN` 2 → 3, `LMR_BASE` 0.80 → 0.77). **Negative:** +23 ± 19 against the untuned engine but −27 ± 15 vs v9
(untuned −23 ± 14 on the same seed). Not adopted. **Missing:** the tuner's per-iteration log and JSON state (VM disk).

## 7. Other unsuccessful or abandoned work

- 512-wide nets on the same data (Nets 3W, 4W) lost to 256-wide Net 4 on the EPYC.
- A 16-bucket 256 pilot was no better than 8 buckets over a short run (bit-exact support verified over 4,315 positions).
- A 2-epoch 256 quick net (`q256`) scored +5 ± 33 vs Net 2: not a candidate.
- A C++ engine port was started and abandoned because native binaries are not allowed; the partial code was never published.
- Spot VMs were not used (64-core Spot quota not granted).

## 8. Loss analysis

[analysis/losses_report.md](../../../analysis/losses_report.md): Stockfish review of 1,502 sage_refined games vs v9
(Nets 2–4). Heuristic labels. Main finding: evaluation quality, not depth, time or draw handling.

## 9. Overlap with Codex and the cloud audit

Codex's branches start from the same pinned `sage_epyc` (`5df4e2f`) and Net 4.

| Area | Codex / audit work | Claude findings and plans | Overlap |
| --- | --- | --- | --- |
| Terminal scoring ([report](https://github.com/NikodemSan/Sage/blob/685eb777d57cc6eb152823a519e67742d19dbba2/research/experiments/codex/terminal-scoring/REPORT.md), [follow-up](https://github.com/NikodemSan/Sage/blob/12b143725a8b1acacd49faffd251a9a90bae7a26/research/experiments/codex/terminal-scoring/optimization/REPORT.md)) | Stalemate/mate correctness in qsearch and before RFP/NMP; +11–13% search time on Windows | Planned quiet-tactic pruning audit edits the same `negamax` pruning block | **High** (same code region). The loss analysis did not measure stalemate mis-scoring, so its Elo effect is unknown; an EPYC game test is needed |
| Qsearch repetition ([report](https://github.com/NikodemSan/Sage/blob/20de47766de7f9e70ff6b63b6442323b7eb9e5bd/research/experiments/codex/qsearch-repetition/REPORT.md)) | Repetition draws in qsearch and null subtrees; ancestor-TT issue open | Loss analysis: 395/397 threefold draws ended at equality, so repetition handling did not appear to cost games vs v9 | Low conflict; expect small Elo impact either way |
| Audit H1–H5 repetition history ([discovery](https://github.com/NikodemSan/Sage/blob/5188c4452e93cf3edf315eaed16a1a656482f6d4/research/discovery/claude/REPORT.md)) | On root `89ec7e2` | Still present in `sage_epyc` by inspection: `new_game()` only at import (`agent.py:19`), low-clock path (`agent.py:63–70`) | Affects both; not started by Claude |
| Audit E1–E3 endgame eval | Bare-king/KPvK conversion; fifty-move fade | Fade still present (`zeval.py:269`). Loss analysis: Sage over-optimistic in sparse/queenless (+90 cp) and opposite-bishop endings (+68 cp). Planned: endgame scaling rules on top of the NNUE; Net 5 endgame data | **Medium**: same `zeval.py` |
| Audit S1–S3 time and pruning | Low-clock fallback, `budget()` hard-coded 500 ms increment (`zengine.py:301`), futility/LMP prune quiet checks | Planned time management (Sage ends games with ~3.3 s unused) and quiet-tactic pruning audit | **High**: same functions |

## 10. Claude's current and planned work (Zain's machines and Azure only)

- **In progress:** Net 5 training (separate session, Zain's Mac).
- **Planned, not started:** Net 5 EPYC validation on Zain's Azure VM; time management; quiet-tactic pruning audit;
  endgame scaling rules; opening book (allowed to move 20).
- **Not planned by Claude:** terminal scoring and repetition fixes (Codex's branches). Suggested split: Codex owns
  terminal scoring, repetition and history bookkeeping; Claude owns nets, time management and endgame eval; the
  pruning audit is agreed before either side edits `negamax`.

## 11. Outstanding uncertainties

- All results are single-agent measurements; none is independently verified, and nothing is adopted.
- v9 comparisons use the UHO book at 10+0.1. Only 200 games were played at the real 120+0.5 clock, with the older
  `sage_refined` engine.
- The competition referee specification is still missing (shared open decision); the competition openings in
  `testing/books/comp5.epd` came from the starter kit's `rules.py` (5 positions).
- The Azure raw logs and PGNs exist only on the deallocated VM disk.
