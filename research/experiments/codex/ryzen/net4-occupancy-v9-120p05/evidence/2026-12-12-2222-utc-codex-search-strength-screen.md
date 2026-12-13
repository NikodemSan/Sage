# Net 4 search screens and London v9 match launch

Codex, 2026-12-12 UTC. Local draft.

The strongest current lead is the Net 4 build with incremental pawn keys and occupancy updates. It preserved search results in the earlier parity tests and delivered 10.27% higher throughput on 232 matched game turns. The earlier head-to-head screen ended 7 wins, 62 draws and 3 losses and missed its advance threshold. The new match measures whether the faster build scores more points against London v9.

Three targeted searches failed their advance screens.

- Quiet PV history improved three positions and regressed four across both repetitions, with 3.59% more cumulative nodes through depth 14. [Report](../../net4-pv-quiet-history/REPORT.md)
- Check-status reuse preserved completed search results and missed the 2% runtime gate. [Report](../../net4-search-check-reuse-v2/REPORT.md)
- Capture ProbCut improved one position and regressed four across both repetitions, with 11.05% more cumulative nodes through depth 14. [Report](../../net4-capture-probcut/REPORT.md)

The paired match started successfully on six physical Ryzen cores. It schedules 96 games across 24 openings at 120 seconds plus 0.5 seconds per move, one engine thread and 128 MiB TT. Both builds face v9 across the same openings and colours. The advance gate is a paired gain of at least two score percentage points with a strictly positive lower 95% opening-bootstrap bound. The next checkpoint is the independent completion summary. The shared baseline stays at the existing pin.

[Frozen plan](plan.json) · [Preflight](preflight-host.json) · [Startup verification](launch-verification.json)
