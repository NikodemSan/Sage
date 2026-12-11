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
| Claude (cloud) | [Report](https://github.com/NikodemSan/Sage/blob/5188c4452e93cf3edf315eaed16a1a656482f6d4/research/discovery/claude/REPORT.md) on branch `discovery/claude` (commit `5188c4452e93cf3edf315eaed16a1a656482f6d4`, published 2026-12-11 from the cloud session's Git bundle; checksums and its MANIFEST.sha256 verified by local Claude). Read-only audit of root baseline `89ec7e2`: confirmed correctness, search and eval issues with repro scripts, variant diffs, bench data and endgame tallies. Missing raw specialist output is listed in its section 11. Not merged into `main`. |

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
| Codex terminal scoring and qsearch repetition | Linked from [CONTEXT.md](../CONTEXT.md). |

Existing Zain/Claude implementations are separately linked from
[CONTEXT.md](../CONTEXT.md). The completed cloud audit is now preserved on `discovery/claude`; Claude's other raw evidence
is collected under `experiments/claude/`, with remaining gaps listed there.

Only the index and relevant report sections/artifacts need to be read for a task;
the whole research collection is not startup context. No experiment schema,
database or permanent research workflow is defined by this layout.
