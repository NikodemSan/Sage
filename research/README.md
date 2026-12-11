# Shared research

This is a small index of research records, grouped initially by activity and
contributor. Paths may change as the project develops. Availability of an artifact
does not establish validation, adoption or permission to develop it further.

## Competition reference

- [Recovered post-Day-1 participant rules](competition/rules.md), preserved verbatim.
- [Rules, process contract and referee notes](competition/README.md), including
  benchmarking implications and the limits of the public starter evidence.

## Discovery

| Collection | Location and status |
| --- | --- |
| Codex | [Report](discovery/codex/REPORT.md): read-only audit of root baseline `89ec7e2826f5118538d043fef1d7c825709c1f48`. Original findings and proposals are preserved with supporting evidence and explicit gaps. |
| Claude (cloud) | [Report](discovery/claude/REPORT.md) and [checksum manifest](discovery/claude/MANIFEST.sha256). Audit of root baseline `89ec7e2`, imported as research from [the original bundle export at `5188c44`](https://github.com/NikodemSan/Sage/tree/5188c4452e93cf3edf315eaed16a1a656482f6d4/research/discovery/claude). Local Claude and Codex verified the retained manifest. Section 11 records missing specialist output, redactions and reproduction limits. See the [competition reference](competition/README.md) for rules recovered after the audit. |

The Codex report can be retrieved by topic:

- [Original consolidated report](discovery/codex/REPORT.md#original-consolidated-report)
- [Confirmed issues](discovery/codex/REPORT.md#4-confirmed-issues)
- [Unsuccessful experiments](discovery/codex/REPORT.md#5-lessons-from-unsuccessful-experiments)
- [Retained probe commands and output](discovery/codex/REPORT.md#retained-supporting-evidence)
- [Evidence gaps and limits](discovery/codex/REPORT.md#evidence-gaps-and-limits)

## Experiments

| Collection | Location and status |
| --- | --- |
| Claude engineering handoff | [research/experiments/claude/REPORT.md](experiments/claude/REPORT.md): exact candidate (`sage_epyc` @ `3721a79`/`5df4e2f`, Net 4), London v9 opponent, net provenance for Nets 1–4 (Net 5 in progress), EPYC speed, SPSA, negative results, raw logs and PGNs, overlap with Codex work. Claude-measured; not independently verified. |
| Claude Net 5 | [Overnight report at `1718bd3`](https://github.com/NikodemSan/Sage/blob/1718bd3e7233e1e9eb5f25dffdef54ca2924baf1/NET5_RESULTS.md) links four network exports, tooling, preliminary match results and negative experiments. Raw overnight PGNs and training logs remain unpublished. |
| Codex terminal scoring and qsearch repetition | Linked from [CONTEXT.md](../CONTEXT.md). |
| Codex en passant hashing and API history | [En passant report](https://github.com/NikodemSan/Sage/blob/bb98ccd25c64f2d1f53b042654f02d56bad59ccd/research/experiments/codex/ep-hashing/REPORT.md) and [API history report](https://github.com/NikodemSan/Sage/blob/bea877f4a6c8342d9f17a150e2e2d744366c99e9/research/experiments/codex/api-history/REPORT.md). Independent Net 4 branches, locally verified and unpromoted. |
| Codex Net 4 search scaling | [Matched-state diagnosis for game 283](https://github.com/NikodemSan/Sage/blob/9cee0ac7da20f4ddc835fe39914117127b8adfaf/research/experiments/codex/search-scaling/MATCHED-STATE.md), including replay script and checksummed raw state evidence. |

Existing Zain/Claude implementations are separately linked from
[CONTEXT.md](../CONTEXT.md). The `discovery/claude` branch retains the original
export. Earlier Claude engineering evidence is under `experiments/claude/`, with
remaining gaps listed there.

Only the index and relevant report sections/artifacts need to be read for a task;
the whole research collection is not startup context. The lightweight testing
and retention workflow is in [AGENTS.md](../AGENTS.md).
