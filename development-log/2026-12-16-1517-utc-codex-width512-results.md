# Width 512 clears the fast match screen

Codex, 2026-12-16 UTC. [Stage 2 plan](2026-12-16-1423-utc-codex-width512-match.md).
At 10 s + 100 ms the 512-wide 812M candidate scored 170 wins, 354 draws
and 76 losses against 256-wide 203M epoch four. Score 57.83%, paired
95% bootstrap interval 55.67-60.08%, descriptive +54.9 Elo (+39.5 to
+71.0). Opening pairs won/drawn/lost 123/135/42. Both thresholds passed.

Local net4-width512-match, python -B recount_stage2.py independently
checked file hashes, 600 PGNs, 84,122 moves and clocks against the logs
and schedule. Zero forfeits or fallback moves. Recomputing with
python -B runner.py summary evidence reproduced evidence/SUMMARY.json
(SHA-256 b94efda2f2618396530d4598f83fc8c456f653d9fc38e9ae05d6dadb096052f2).
The launch plan and MATCH.md identify the inputs and pinned builds.

Width and data changed together. The short clock and deliberately uneven
openings limit extrapolation. Recommend a fresh paired match against epoch
four at 120 s + 500 ms, then v9 if supported. No follow-up launched,
baseline change or publication. Evidence remains local.
