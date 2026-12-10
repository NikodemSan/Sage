# Sage: Codex discovery report, 2026-12-10

Author: Codex, with Architecture, Search, Evaluation and Infrastructure specialist
subagents; key findings independently checked by the parent agent.

Scope: read-only discovery of the original root engine at
[`89ec7e2826f5118538d043fef1d7c825709c1f48`](https://github.com/NikodemSan/Sage/tree/89ec7e2826f5118538d043fef1d7c825709c1f48).
Weights SHA-256:
`a125eec4724273573931c69535c88a5847bc6a297b9bce4cfa1ecb97f130c662`.

This document preserves the original consolidated discovery report and available
supporting evidence from that session. Heading levels, typography and file links
have been normalized for repository use; the substantive report is retained.
Statements about missing infrastructure describe the audited
baseline at the time, not all later branches. The later GitHub inspection found
Zain/Claude work on `claude-refined`; [CONTEXT.md](../../../CONTEXT.md) indexes it separately.
No new engine tests were run to prepare this preservation document. Roadmap items,
workflow suggestions and thresholds below remain proposals, not adopted policy.
This historical report is organized by discovery activity and author; its location
does not establish a permanent research or experiment layout.

## Original consolidated report

Sage has a working local baseline and several reproducible correctness problems worth addressing before further strength tuning. The existing evidence supports retaining the compact NNUE and Stage 3 lineage while rebuilding the validation process around them.

All four specialist reviews completed. The three available subagent slots required running Infrastructure after Architecture finished. I independently checked key findings with the compiled engine. **No files were modified, dependencies installed, commits created, or changes pushed. Git status remains clean.**

### 1. Current architecture

The reviewed baseline is commit `89ec7e2826f5118538d043fef1d7c825709c1f48`.

| Component | Responsibility |
|---|---|
| [agent.py](../../../agent.py) | Competition entry point: `get_move(fen, time_left_ms) -> UCI move`; fallback selection, legality checking and telemetry |
| [zengine.py](../../../zengine.py) | Persistent engine state, iterative deepening, aspiration windows, time allocation, game history and anti-repeat rescue |
| [zboard.py](../../../zboard.py) | 10x12 mailbox board, packed moves, pseudo-legal generation, make/unmake, attack detection and Zobrist hashing |
| [zsearch.py](../../../zsearch.py) | Numba PVS/negamax, quiescence, TT, pruning and move ordering |
| [zeval.py](../../../zeval.py) | Quantized residual NNUE, tapered material/PST baseline, material/rule-50 scaling and endgame mop-up |
| [sl_spec.py](../../../sl_spec.py) | Feature orientation, network dimensions and numerical contract |

Search includes null-move pruning, reverse futility, futility and late-move pruning, late-move reductions with re-search, check extensions, internal iterative reduction, killers and history ordering. Quiescence searches captures/promotions and legal check evasions, with explicit terminal-position checks.

The direct-mapped TT contains **8,388,608 entries**, occupying **128 MiB** across its two arrays. Its size is compiled into search; the constructor parameter does not independently make it configurable.

The evaluator is:

```text
6,144 king-bucketed features
    -> 256 accumulator channels per perspective
    -> SCReLU
    -> eight piece-count output heads
    -> learned residual + fixed material/PST baseline
    -> final scaling and narrow endgame terms
```

Weights use `int16`, accumulators `int32`, and output arithmetic `int64`. Lazy accumulator updates avoid immediately processing every feature delta; king-region changes rebuild the affected perspective.

Import eagerly compiles pinned Numba signatures, warms three positions, and resets game state. Normal imports can write a disk cache; discovery runs explicitly disabled this.

### 2. Competition constraints

The repository records the following constraints:

| Constraint | Repository evidence |
|---|---|
| Python 3.12; one AMD EPYC 9V74 core; 2 GB RAM | Archived participant-spec summary |
| No network or GPU; process suspended during opponent turn | Archived participant-spec summary |
| 120 seconds + 0.5 seconds per move | Archived participant-spec summary |
| 50 MB uncompressed submission cap | Archived participant-spec summary |
| FIDE draw rules; 600-ply referee cap | Archived participant-spec summary |
| Endgame tablebases permitted | Archived participant-spec summary |
| **30-second final initialization limit**, reduced from 90 seconds | README and active compilation comments |

Sources: [archived competition notes](../../../archive/fable/v6/NOTES.md) and [final initialization account](../../../README.md).

These are repository records. The official rules and referee implementation are absent. Before implementation, recover the exact dependency whitelist, lifecycle, clock accounting, draw adjudication, and resource enforcement.

### 3. Local environment readiness

The installed runtime works:

| Item | Finding |
|---|---|
| Python | 3.14.2; only interpreter listed by `py` |
| NumPy / Numba / llvmlite | 2.4.3 / 0.64.0 / 0.46.0; imports succeeded |
| python-chess | Package 1.999, underlying `chess` 1.11.2 |
| `pytest`, `psutil` | Missing; prospective development dependencies |
| Stockfish | Not found on PATH; optional for external comparisons |
| Target-compatible Python 3.12 environment | Not established |
| Dependency manifest, lockfile, current root tests or CI | Absent |
| CPU/RAM identification through CIM | Access denied; resource compliance remains unmeasured |

The active Python files, weights and provenance total approximately **3.24 MB**, comfortably below the recorded submission cap. Packaging must exclude archives.

Independent checks performed:

- Full `agent` import with disk caching disabled: **12.376 seconds** from the import call in one process. A second process reported **10.838 seconds** using the engine's narrower timer.
- Exactly **one compiled signature** each for negamax and quiescence.
- Three depth-3 perft positions passed: **8,902; 97,862; 2,812** leaves.
- **256 sampled positions and 256 transitions** passed legal-move comparison, state restoration, incremental/full hash agreement, and sampled lazy NNUE/metadata comparisons against full refresh.
- Actual API smoke test returned legal `g1f3`.
- Weight SHA-256 matches provenance.
- All six source hashes match provenance after CRLF-to-LF normalization. Raw working-tree differences are line endings.
- All 70 archived Astra tablebase files match their local size/hash manifest. External authenticity was not reverified.

These establish useful local readiness, **not certification on the competition host**. Peak memory, enforced single-core execution, repeated startup distributions and full-game clock safety remain untested.

### 4. Confirmed issues

#### A. TT scores cross incompatible rule-50 contexts

The hash excludes the halfmove clock, while evaluation depends on it. TT cutoffs do not validate that context. See [evaluation scaling](../../../zeval.py) and [TT cutoffs](../../../zsearch.py).

I reproduced this using compiled search:

```text
Position: 8/8/8/8/8/7k/8/KQ6 w - - 0 1

Depth-1 non-root full-window search, halfmove 0:   +607 cp
Same board, halfmove 99, warm TT:                  +607 cp
Same halfmove-99 search, cleared TT:                  0 cp
```

This demonstrates incorrect score reuse. Repetition-dependent descendant scores introduce another context dependency, although that case was not independently reproduced here.

**Priority:** high. The remedy needs careful performance testing because earlier context-aware TT approaches were rejected for overhead.

#### B. Illegal en-passant changes repetition identity

[Hashing](../../../zboard.py) includes an EP square when an adjacent pawn exists, without checking whether the capture is legal.

Reproducer:

```text
k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1
```

`e5xd6 e.p.` exposes White's king to the rook and is illegal. Python-chess confirms no legal EP capture. Nevertheless, compiled Sage hashes this differently from the equivalent position with EP `-`.

**Consequence:** equivalent positions can fail to match for repetition. Incremental and recomputed hashes agreeing with each other does not catch this shared semantic error.

#### C. Low-clock fallback omits history

At `<100 ms`, [the wrapper](../../../agent.py) returns without recording the current position or selected child position.

A compiled API call at 99 ms left an initially empty `game_hashes` empty. With the increment, a later turn can resume normal search using incomplete history.

The omission is confirmed; its match impact needs a persistent-game regression.

#### D. Approximate SEE can discard a safe capture

Reproducer:

```text
5k2/7p/5n2/8/8/3B4/8/K4R2 w - - 0 1
```

`Bxh7` is legal and nonchecking. The apparent defender, `Nf6`, cannot recapture because it is pinned to `Kf8` by `Rf1`.

Compiled [SEE](../../../zsearch.py) returns **-230 cp**, causing the quiescence filter to discard this capture when reached.

This is a confirmed limitation of intentional selective search. Its overall strength cost remains unmeasured; a full legal SEE may cost more than it gains.

#### E. Reproducibility and validation gaps

- Model loading does not validate shapes, feature contract, baseline identity or checksum. `Engine` also silently retains dummy weights when a requested path is missing. The submitted wrapper currently checks its real asset earlier, so this is principally an engine-interface weakness.
- Provenance's leading description says 4M TT entries; active code uses 8M. Several inherited descriptions represent earlier behavior.
- The printed initialization timer excludes the preceding `chess` import and interpreter startup.
- No current environment definition, test suite or benchmark runner accompanies the final build.
- Training cannot be reproduced: dataset/checkpoint hashes survive, but training programs, data reconstruction, original checkpoint and verification rows do not.

#### Findings that remain hypotheses or historical limitations

- Process reuse across games may contaminate history: the wrapper has no explicit game-boundary input. Whether this matters depends on the referee lifecycle.
- KBN conversion remains unreliable according to the README; this review did not run a conversion tournament.
- No NNUE arithmetic defect was found. In particular, the apparently unused `b1` is duplicated in the embedding's final row and matches it.
- The claimed approximately 3100 Elo is a historical benchmark estimate, not a reproduced rating.

### 5. Lessons from unsuccessful experiments

| Approach | Recorded outcome | Engineering implication |
|---|---|---|
| Larger Parable network | Evaluation cost outweighed capacity gains | Judge networks by equal-clock strength |
| Sage trained on 339M samples | Reportedly worse than 150M | More training alone is not acceptance evidence |
| Stage 2C refactor | Slower | Preserve hot-path simplicity |
| History-aware TT stages | Excess bookkeeping | Correctness remedies need measured cost |
| Stage 8F progress preference | Did not reliably change desired choices | Measure completed conversion |
| Improving/SEE/history-LMR bundle | Recorded 30% score | Separate factors before attributing effects |
| Singular/multicut extensions | Recorded 41%, plus ~7 seconds compilation | Startup belongs in promotion gates |
| Larger TT in Fable | Reverted after target-EPYC tests | Available RAM does not imply useful TT growth |

The [final provenance](../../../provenance.json) and [Astra build report](<../../../archive/Sage (outdated)/v3 astra/astra is NOT tuff/BUILD_REPORT.md>) preserve valuable negative results. However, many trials contain only 8-40 games. They justify caution, not precise Elo conclusions.

Fable's legal EP hashing, exchange handling and capture history, plus Astra's tablebase policy, are useful experiment references. None is an established upgrade for final Sage without fresh testing.

### 6. Required testing and benchmarking infrastructure

The archived [verification suite](<../../../archive/Sage (outdated)/v3 astra/astra is NOT tuff/tests/verify.py>) is a useful starting design, but cannot be run unchanged against the root engine:

- It expects old model paths and wrapper internals.
- Its evaluator reference omits final scaling and mop-up.
- Integration/match scripts use Unix-only `resource`.
- Subprocess pipe waiting needs Windows adaptation.
- Startup checks allow 90 seconds.
- TT environment overrides do not affect the root constant.
- Some telemetry expects attributes absent from the final engine.

The replacement infrastructure should provide:

| Layer | Required evidence |
|---|---|
| Build identity | Commit, source/model hashes, actual flags and array sizes, dependencies, harness version |
| Chess correctness | Known perfts; independent legal-move oracle; state/hash restoration; EP, promotion, castling, repetition and mate/rule-50 cases |
| NNUE correctness | Independent integer oracle; incremental versus refreshed accumulators; lazy chains, nulls, king regions and all output heads |
| Resources/API | External startup timer, peak memory, low clocks, persistent games, cache unavailable/reusable, legal outputs |
| Search performance | Fixed-depth and fixed-work timing, nodes, NPS, reached depth, move/score, TT state and tail latency |
| Endgames | Oracle WDL, conversion rate, plies, repetitions, stalemates and rule-50 failures |
| Strength | Paired openings, reversed colours, real API clocks, raw PGNs and per-move records |

Keep development positions separate from frozen validation positions. Baseline-versus-baseline matches should detect harness bias before candidate testing.

Forty games should serve as a smoke test. Promotion needs a predefined fixed-size confidence analysis or sequential test using paired-opening statistics. A run ending without sufficient evidence is **inconclusive**.

### 7. Prioritised roadmap and acceptance criteria

These are proposed gates for review.

| Priority | Work | Measurable acceptance |
|---|---|---|
| **P0** | Recover competition contract; freeze environment and baseline | Both machines reproduce identified source/model/environment and agreed execution rules |
| **P0** | Build portable correctness/resource/match harness | Exact perfts; zero unexpected legal-move/state/hash/NNUE mismatches over >=10,000 seeded positions plus explicit fixtures |
| **P1** | Legal EP hashing and low-clock history | Pinned-EP equivalence, legal-EP distinction, incremental hashes, low-clock repetition sequences all pass |
| **P1** | TT context remedy | Reproduced warm/clean rule-50 divergence resolved; history-context fixtures pass; agreed performance/noninferiority gate |
| **P1** | NNUE asset validation | Current asset passes; missing, malformed and incompatible assets fail clearly before play |
| **P1** | Endgame conversion baseline | Frozen KQK/KRK/KBBK/KBNK corpus, both colours, measured conversion and WDL preservation |
| **P2** | SEE safeguards; scaling/mop-up ablations; capture history; TT sizing | One factor per experiment; targeted regressions pass; measured equal-clock benefit |
| **P3** | Training or architecture changes | Recover reproducible training/export pipeline first; demonstrate equal-clock gain within all resource limits |

Cross-cutting gates:

- **Startup:** all of at least ten target-equivalent cold runs below 30 seconds; proposed margin target <=24 seconds.
- **Resources:** package below the agreed 50 MB interpretation and peak memory below 2 GB.
- **Reliability:** zero illegal outputs, uncaught exceptions or clock forfeits in the agreed API stress suite.
- **Pure optimization:** preserve deterministic moves, scores and nodes where semantics should remain unchanged; proposed useful timing gain >=3%, with uncertainty reported.
- **Endgame change:** zero oracle-WDL regressions; all positions in the agreed elementary conversion corpus finish before a claimable draw where the starting state permits that outcome.
- **Heuristic change:** pass predefined strength testing. Correctness fixes can use a separately agreed noninferiority criterion.

### 8. Dependencies, parallel work and engineering workflow

The dependency chain should be:

```text
Competition contract + immutable baseline
    -> portable harnesses and shared result schema
    -> baseline reproduction on both machines
    -> independent narrow candidates
    -> reciprocal verification
    -> serial integration and combined testing
    -> cross-machine orchestration
```

Codex and Zain's Claude Code can initially work independently:

| Workstream | Suggested ownership | Dependency |
|---|---|---|
| Board/hash/lifecycle oracle tests | Codex | Frozen baseline |
| Portable process, clock, memory and match runner | Zain | Agreed competition contract |
| NNUE oracle and endgame corpus | Separate bounded task | Frozen numerical contract |
| EP/history, TT-context and SEE candidates | Separate branches | Relevant regression harness |
| Integration | One designated integrator | Independent reproduction |

Each task should state its hypothesis, owned files/interfaces, expected cost, acceptance criteria and exact baseline. The implementer supplies raw evidence; the other collaborator reproduces selected checks from the recorded revision.

Maintain an experiment registry containing **accepted, rejected and inconclusive** outcomes. Preserve failed approaches and their conditions. Integrate candidates serially and retest combinations: independently positive changes can interact negatively.

For eventual orchestration, first standardize versioned task/result records, content-addressed artifacts and reproducible commands. Then add run IDs, leases, heartbeats, retries, cancellation and idempotent result submission. Central automation should distribute jobs whose evidence can already be reproduced manually.

## Retained supporting evidence

The following commands and output excerpts are transcribed from the original
tool calls/results still available in this chat. They were executed against the
baseline above, from the repository root in PowerShell with `python -B -` receiving
a here-string. They are historical ad hoc probes, not new testing infrastructure.
Code formatting/comments have been normalized for readability; no new results
are claimed. Engine disk caching was disabled; compilation occurred in memory.

### Import, EP identity, perft and API probe

Invocation: `@'` followed by the Python below, then `'@ | python -B -` on its own
line. Runtime: Windows 11 x64, Python 3.14.2, NumPy 2.4.3, Numba 0.64.0,
llvmlite 0.46.0 and chess 1.11.2. No CPU affinity or memory limit was enforced.

```python
import os, sys, time, json
os.environ['SAGE_NUMBA_CACHE'] = '0'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
    os.environ[k] = '1'
t = time.perf_counter()
import agent, chess, numpy as np, zboard as zb, zsearch as zs
print('FULL_IMPORT_SECONDS', round(time.perf_counter() - t, 3), flush=True)
print('CACHE_DISABLED', zb.NUMBA_CACHE is None, flush=True)
fen = 'k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1'
b = chess.Board(fen)
print('PINNED_EP', b.is_valid(), b.has_legal_en_passant(), b.has_pseudo_legal_en_passant(), flush=True)
bd, st, u, hs = zb.new_state()
zb.set_fen(bd, st, fen)
a = int(zb.compute_hash(bd, st))
zb.set_fen(bd, st, fen.replace(' d6 ', ' - '))
print('PINNED_EP_HASH_EQUAL', a == int(zb.compute_hash(bd, st)), flush=True)
for fen, depth, expected in [
    (chess.STARTING_FEN, 3, 8902),
    ('r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1', 3, 97862),
    ('8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1', 3, 2812),
]:
    bd, st, u, hs = zb.new_state()
    zb.set_fen(bd, st, fen)
    hs[0] = zb.compute_hash(bd, st)
    buf = np.zeros((zb.MAX_PLY + 2, 256), np.int32)
    n = zb.perft(bd, st, u, hs, depth, buf)
    print('PERFT', depth, n, expected, n == expected, flush=True)
agent.ENGINE.new_game()
m = agent.get_move(chess.STARTING_FEN, 1000)
print('API_SMOKE', m, chess.Move.from_uci(m) in chess.Board().legal_moves,
      json.dumps(agent.ENGINE.last_info), flush=True)
print('COMPILED_SIGNATURES', len(zs.negamax.signatures), len(zs.qsearch.signatures), flush=True)
```

Retained output excerpt (the long `API_SMOKE` JSON is summarized below):

```text
sage-stage3er2-highvar-20260912 init=12.299s weights=a125eec4724273573931c69535c88a5847bc6a297b9bce4cfa1ecb97f130c662
FULL_IMPORT_SECONDS 12.376
CACHE_DISABLED True
PINNED_EP True False True
PINNED_EP_HASH_EQUAL False
PERFT 3 8902 8902 True
PERFT 3 97862 97862 True
PERFT 3 2812 2812 True
S3E g1f3 d10 s27 n103298 t104.019 stop0
COMPILED_SIGNATURES 1 1
```

The API JSON recorded legality `True`, depth 10, score 27 cp, 103,298 nodes,
elapsed 104.019 ms, soft/hard budgets 68/170 ms, `stop=0`, and no anti-repeat
rescue. This time-dependent search is not expected to reproduce identical nodes
on another host. Numba also warned that the object-mode timing block cannot run
in parallel despite `nogil=True`; that warning was not an execution failure.

### SEE, TT context, differential checks and low-clock history

The second process used the same invocation and environment. The recorded script:

```python
import os, time, random, json
os.environ['SAGE_NUMBA_CACHE'] = '0'
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMBA_NUM_THREADS'):
    os.environ[k] = '1'
import agent, chess, numpy as np, zboard as zb, zsearch as zs, zeval as ze
E = agent.ENGINE
fen = '5k2/7p/5n2/8/8/3B4/8/K4R2 w - - 0 1'
E.new_game()
E.set_position(fen)
b = chess.Board(fen)
n = zb.gen_moves(E.bd, E.st, E.mvbuf[0], False)
m = next(x for x in E.mvbuf[0, :n] if zb.move_to_uci(x) == 'd3h7')
print('SEE', int(zs.see_capture(E.bd, E.st, int(m))),
      'CAPTURE_LEGAL', chess.Move.from_uci('d3h7') in b.legal_moves, flush=True)
b.push_uci('d3h7')
print('PINNED_RECAPTURE_LEGAL', chess.Move.from_uci('f6h7') in b.legal_moves,
      'GIVES_CHECK', b.is_check(), flush=True)
fen = '8/8/8/8/8/7k/8/KQ6 w - - 0 1'
E.new_game()
E.set_position(fen)
E.st[zb.ST_PLY] = 1
E.hs[1] = zb.compute_hash(E.bd, E.st)
ze.nn_refresh(E.bd, E.acc, 1, E.w1, E.b1)
def neg(a, b):
    E.sinfo[:] = 0
    E.tinfo[0] = time.perf_counter() + 10
    return int(zs.negamax(E.bd, E.st, E.undo, E.hs, E.mvbuf, E.scbuf,
                         1, a, b, E.sinfo, E.tinfo, E.tt_key, E.tt_data,
                         E.killers, E.history, E.mode, E.tbl_mg, E.tbl_eg,
                         E.acc, E.w1, E.w2, E.b2, True))
x = neg(-32000, 32000)
E.st[zb.ST_HALF] = 99
y = neg(5000, 5001)
E.tt_key[:] = 0
E.tt_data[:] = 0
z = neg(5000, 5001)
print('TT_CONTEXT', 'half0', x, 'half99_warm', y, 'half99_clean', z, flush=True)
rng = random.Random(20261210)
positions = transitions = 0
starts = [chess.STARTING_FEN,
          'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1',
          '4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1',
          '4k2r/6P1/8/8/8/8/8/4K3 w - - 0 1']
for game in range(8):
    b = chess.Board(starts[game % 4])
    E.new_game()
    E.set_position(b.fen(en_passant='fen'))
    made = []
    for p in range(32):
        ply = int(E.st[zb.ST_PLY])
        n = zb.gen_moves(E.bd, E.st, E.mvbuf[ply], False)
        moves = {}
        bd0, st0 = E.bd.copy(), E.st.copy()
        for m in list(E.mvbuf[ply, :n]):
            if zb.make_move(E.bd, E.st, E.undo, E.hs, m):
                moves[zb.move_to_uci(m)] = m
                assert E.hs[E.st[zb.ST_HISTLEN] + E.st[zb.ST_PLY]] == zb.compute_hash(E.bd, E.st)
                zb.unmake_move(E.bd, E.st, E.undo, m)
            assert np.array_equal(E.bd, bd0) and np.array_equal(E.st, st0)
        assert set(moves) == set(m.uci() for m in b.legal_moves)
        positions += 1
        if p % 3 == 2 or not moves:
            ze.ensure(E.bd, E.acc, ply, 0, E.w1)
            ze.ensure(E.bd, E.acc, ply, 1, E.w1)
            fresh = np.zeros_like(E.acc)
            ze.nn_refresh(E.bd, fresh, ply, E.w1, E.b1)
            h = E.w1.shape[1]
            assert np.array_equal(E.acc[ply, :, :h], fresh[ply, :, :h])
            assert np.array_equal(E.acc[ply, :, h+12:h+16], fresh[ply, :, h+12:h+16])
        if not moves:
            break
        preferred = ['', 'e1g1', 'e5d6', 'g7h8q'][game % 4]
        u = preferred if p == 0 and preferred in moves else rng.choice(sorted(moves))
        m = moves[u]
        ze.nn_push(E.bd, E.st, m, E.acc, ply, E.w1)
        assert zb.make_move(E.bd, E.st, E.undo, E.hs, m)
        b.push_uci(u)
        made.append(m)
        transitions += 1
    for m in reversed(made):
        zb.unmake_move(E.bd, E.st, E.undo, m)
print('DIFFERENTIAL_PASS', positions, transitions, flush=True)
E.new_game()
before = list(E.game_hashes)
m = agent.get_move(chess.STARTING_FEN, 99)
print('LOW_CLOCK_HISTORY', m, len(before), len(E.game_hashes), 'LAST_MOVE', E.last_move, flush=True)
```

Retained output:

```text
sage-stage3er2-highvar-20260912 init=10.838s weights=a125eec4724273573931c69535c88a5847bc6a297b9bce4cfa1ecb97f130c662
SEE -230 CAPTURE_LEGAL True
PINNED_RECAPTURE_LEGAL False GIVES_CHECK False
TT_CONTEXT half0 607 half99_warm 607 half99_clean 0
DIFFERENTIAL_PASS 256 256
LOW_CLOCK_HISTORY g1h3 0 0 LAST_MOVE 138292
```

`LAST_MOVE` is stale state, not the returned fallback move. The history counts
demonstrate the omission; the prior value is not needed to establish that finding.
The TT probe is a deliberately constructed non-root search state, not a recorded
match failure. No tests here establish the bugs' Elo impact.

### Additional retained checks and source references

- Dependency discovery used `importlib.util.find_spec`; installed versions used
  `importlib.metadata.version`, followed by successful imports of NumPy, Numba,
  llvmlite and chess. `py -0p` listed only Python 3.14. All six root Python files
  passed `ast.parse`. `Get-Command` did not find Stockfish on PATH.
- `hashlib.sha256` on `weights.npz` matched the recorded hash. All six Python
  `source_hashes` in root `provenance.json` matched after replacing `b'\r\n'` with
  `b'\n'`. Initial raw mismatches were resolved as Windows line-ending conversion,
  not reported as source corruption; `git config core.autocrlf` returned `true`.
- Weight inspection found `w1 int16[6145,256]`, `b1 int16[256]`,
  `w2 int16[4104]`, `b2 int32` scalar. The Evaluation specialist verified
  `w1[-1] == b1`, embedded MG/EG arrays against `sl_spec`, and the baseline hash.
  Its decorator-stripped probes had NumPy scalar-promotion warnings; they were not
  treated as runtime bug evidence. The compiled probes above checked metadata too.
- Infrastructure reported all 70 archived Astra tablebase files matched their
  local manifest sizes and SHA-256, totaling 4,346,080 bytes. The manifest and data
  remain under [tablebases/](<../../../archive/Sage (outdated)/v3 astra/astra is NOT tuff/tablebases/>).
  The standalone validation command/output was not retained in this document.
- Archived match data remain in [match_summary.json](<../../../archive/Sage (outdated)/v3 astra/astra is NOT tuff/reports/match_summary.json>):
  three rejected candidates scored +1 =4 -3, +0 =5 -3 and +0 =3 -5; retained
  search +1 =7 -0; final-clock API +1 =1 -0. These are historical small samples.
- Baseline source locations: `zboard.compute_hash` line 229; `agent.get_move`
  low-clock path line 26; `zsearch.see_capture` line 128 and qsearch filter near
  line 310; TT cutoff near line 401; `zeval.evaluate` rule-50 scaling near line 215.
  Line numbers refer to the pinned baseline, not future revisions.

## Evidence gaps and limits

- The original discovery created no files. The report, commands and selected
  outputs above were recoverable from this chat and are now preserved as public
  research text; the complete raw terminal transcript, every intermediate result,
  and separate specialist-session logs were not retained as standalone artifacts.
  Private conversation/session links are intentionally omitted.
- The dependency/hash checks, specialist asset checks and tablebase-manifest check
  retain summarized observations but not their complete raw command/output records.
  They can be checked again against the identified baseline and manifest.
- CPU model, enforced affinity and peak RSS were not established. CIM access was
  denied. No repeated target-host startup distribution, competition-clock match
  suite, conversion tournament or measured bug-fix strength result exists from
  this audit. The local startup numbers are single-run observations.
- Original organizer rules/referee, original training scripts/data/checkpoint,
  quantization verification rows and full historical match logs were not supplied.
  Hash metadata and archived summaries do not substitute for those originals.
- Zain/Claude's published testing, training and engine candidate are separately
  indexed in CONTEXT.md. Their presence was checked, not their correctness,
  benchmark validity, adoption or the completeness of its cloud audit preservation.
- The original report's future workflow and orchestration discussion is retained
  as historical planning material only. No such system, fixed experiment process,
  permanent ownership assignment or benchmark acceptance policy is established by
  publishing this document.
