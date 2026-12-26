# Invalid competition-clock run

Codex, 26 December 2026 UTC. The [frozen 360-game plan](MATCH.md) did not finish. No promotion, pooled games or Elo estimate. This decision preceded any score inspection. Both programs and the underlying network stay eligible for a new independent test on the [next reserve](../packed-holdout-20261226/README.md).

The launch check passed. All six streams stopped between 17:02:35 and 17:02:38 UTC by local last-write times. At inspection the supervisor and workers were gone, the [running marker](match/evidence/job-status.json) was stale, and there was no completed summary. No cause was established. The last-written times are observations from the original files, not part of the archived gzip payloads.

The [audit](interrupted.json) checks 113 completed games and six unfinished prefixes, covering 12,437 move requests. All recorded imports, moves, elapsed times, remaining clocks, PGN outcomes for completed games and per-lane schedules agreed. No recorded fallback or move failure before the simultaneous stop. This does not establish why the next replies were missing. No score has been reported or used for selection. The incomplete games have no assigned result.

Reproduce from the root of this folder with `python -B interruption.py` and chess 1.11.2. Each CPU folder under [evidence](match/evidence/) contains the original completed PGNs and a lossless gzip of the whole JSONL stream, including its unfinished game. The replay checks outcomes individually for integrity without aggregating or printing results. Original SHA-256 digests refer to the raw bytes. Private console logs stay local.
