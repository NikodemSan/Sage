# Net 4 pawn-correction key versus London v9

Launched by Codex on 2026-12-12 at approximately 11:42 UTC. Both engine imports
and the first legal move were verified on each of six separate Ryzen cores.
The detached supervisor runs 96 games with 120 seconds plus 500 ms, with
both colours per opening and Sage arm. The plan fixes the complete schedule,
source and network hashes, analysis and stopping rule.

See plan.json, launch-verification.json and launch-affinity.json. The
supervisor will save raw API records, PGNs and lane logs, then write
verification.json for each lane and SUMMARY.json after replay. The trial is a
local score screen on Windows, Python 3.14 and the Ryzen, using competition
timing. All evidence is local at this checkpoint. No results were collected
in the launch turn.
