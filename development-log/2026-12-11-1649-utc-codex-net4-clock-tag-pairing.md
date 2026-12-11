# Net 4 packed TT clock tag paired screen

Codex, 2026-12-11. Launch and replay checkpoint.

- The [TT study](https://github.com/NikodemSan/Sage/blob/28d5a9b7ed29a3d59d52cf3da3e21e373dd24ef9/research/experiments/codex/tt-draw-context/REPORT.md)
  verified incompatible cached evaluations and bounds at differing halfmove
  clocks. The [API pilot](https://github.com/NikodemSan/Sage/blob/b4bedaff5d681f7513b32fe93fb221793172c3de/research/experiments/codex/api-integration/REPORT.md)
  gave eight draws including four ply caps. This screen isolates the tag on
  that three-patch control. Same-clock repetition history remains a separate
  issue.
- Reuse the [replication plan](https://github.com/NikodemSan/Sage/blob/c1584204e0a2458d06637b530ef568bbd869bbb8/research/experiments/codex/api-integration/replication/plan.json)
  with the same 24 starts, colour order, 60+0.5 clocks, 600-ply cap,
  30-second import gate and CPUs 0, 2, 4 and 6. Stop after 48 games.
  Evaluate paired scores and rule-50 exposure descriptively. This screen
  has no adoption threshold.
- The frozen plan digest is
  `1124bac8ed4fb52444560757177826e42ea4e3f1430609d562ba4489e52142b4`.
  The prepare step checked the control against its Git blobs, both arms
  against the published source digests and the full engine directories
  against each other. Only `zsearch.py` differs. Both use the Net 4
  weights SHA-256
  `e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6`.
- The tag scored 20.5/48 with 3 wins, 35 draws and 10 losses. A second
  replay matched all lane results and the summary. The [report and raw
  evidence](../research/experiments/codex/api-integration/clock-tag-paired/REPORT.md)
  are preserved on the isolated experiment branch. Defer adoption.
  Prioritize tracing TT decisions around score swings in the saved losses.
