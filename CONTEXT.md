# Sage project context

Updated: 2026-12-10. This is the project orientation and research index;
[AGENTS.md](AGENTS.md) holds the shared instructions.

## Collaboration and current scope

- Nikodem and Zain collaborate on the public repository
  [NikodemSan/Sage](https://github.com/NikodemSan/Sage).
- Nikodem primarily uses Codex on Windows. Zain primarily uses Claude Code locally
  or in cloud environments. Either may use specialist subagents within task scope.
- The current shared phase is discovery, research preservation and collaborative
  planning.
- GitHub is the current shared persistent workspace. No central orchestrator,
  direct cross-machine agent communication or autonomous experimentation system
  has been established. Structure, responsibilities, branching and benchmarking
  methodology remain open to revision.

See the [development log](development-log/README.md) for recent progress,
experiment status, decisions and blockers.

## Repository orientation

- [README.md](README.md) describes the competition engine and reconstructed
  history. Root `agent.py`, `zengine.py`, `zboard.py`, `zsearch.py`, `zeval.py`,
  `sl_spec.py` and `weights.npz` contain the final submitted Python/Numba engine.
- The interface is `get_move(fen, time_left_ms) -> UCI move`. Stage 3-derived search
  uses a residual NNUE: 6,144 king-bucketed inputs, 256 channels per perspective,
  SCReLU and eight output heads, plus a material/PST baseline and endgame terms.
- [archive/](archive/) contains historical engines, experiments and some tests and
  results. The Git history does not reconstruct the complete original timeline.
- Repository records describe one EPYC core, 2 GB RAM, Python 3.12, offline play,
  120s + 0.5s, a 50 MB submission cap and a final 30s initialization limit. These
  are historical summaries; the authoritative referee/specification is missing.

## Shared research index

Evidence locations checked on 2026-12-10; availability is not validation or adoption.

| Work | Location and status |
| --- | --- |
| Original engine and historical decisions | [README.md](README.md), [provenance.json](provenance.json), and archived notes. Include rejected approaches when reviewing a proposal. |
| Discovery research | [Research index](research/README.md) links the preserved Codex report, retained evidence and planned Claude collection. Detailed investigations stay outside this orientation file. |
| Zain/Claude results summary (10 Dec) | [CLAUDE_REFINED.md](CLAUDE_REFINED.md) and [development-log entry](development-log/2026-12-10-2351-utc-claude-engine-and-net-results.md). Claude-measured on Azure EPYC 9V74; not independently verified. |
| Zain/Claude engine candidate | [sage_epyc/](sage_epyc/): rewritten search + EPYC speed fixes + net `sf_v4_ft`, ≈ −19 ± 13 Elo vs taha_v9 (1,400 games, 10+0.1). Earlier step: [sage_refined/](sage_refined/). Not yet the root baseline; promotion is an open decision. |
| Zain/Claude training work | [training/](training/): datagen, Lichess eval-DB converter, QAT trainer, bit-exact export; nets in `training/nets/`. Net 5 plan: [NET5_HANDOFF.md](NET5_HANDOFF.md) (Zain plans to train it on 10–11 Dec). |
| Zain/Claude Net 5 results (11 Dec) | Branch `claude-net5`: [NET5_RESULTS.md](NET5_RESULTS.md) and [development-log entry](development-log/2026-12-11-0840-utc-claude-net5-overnight-results.md). Four Net 5 nets trained on Zain's Mac; Net 5-A +24 ± 21 vs taha_v9 at 10+0.1 but level with Net 4 head-to-head; not promoted. Claude-measured on a Mac; not independently verified. |
| Zain/Claude testing tools | [testing/](testing/): fastchess match/SPRT runner, Stockfish gauntlet, Python UCI adapter, SPSA tuner. |
| Zain/Claude loss analysis | [analysis/losses_report.md](analysis/losses_report.md): Stockfish review of 1,502 games vs taha_v9; heuristic labels. Main finding: eval quality, not search, is the remaining gap. |
| Archived verification and rejected experiments | [Astra build report](<archive/Sage (outdated)/v3 astra/astra is NOT tuff/BUILD_REPORT.md>), adjacent `tests/` and `reports/`; [Fable notes](archive/fable/v6/NOTES.md). Historical results; harnesses need adaptation for the final root engine and Windows. |

The pinned Claude links identify the work inspected; later branch revisions may
contain more. Local remote-tracking refs can be stale. Some Claude audit reports,
reproductions and raw results may still be confined to a temporary environment;
their full preservation status is unknown. Add durable artifact links as available.

## Open decisions

- Recover the official competition execution contract and original training records.
- Preserve and reconcile both audits, including raw evidence and failed experiments;
  retain disagreements until they are resolved by explicit checks.
- Agree any implementation tasks, baseline promotion, benchmark protocol, branch
  conventions or publication actions through human direction. Earlier roadmap and
  acceptance-threshold suggestions are proposals, not established project policy.
