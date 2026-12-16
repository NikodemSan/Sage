# 512-wide Stage 2 fast screen

Codex, 2026-12-16. Compare the unmirrored 512-wide 811,597,824-position four-pass export with the 256-wide 203M epoch-four reference. This measures the whole candidate, confounding width and data. No baseline change. Both use sage_epyc at 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. See evidence/plan.json for hashes and schedule, assessment for training checks and Stage 1.

Use python -B select_starts.py with the sibling inputs identified in the script. Opening selection is independent of Sage. TWIC 1600 game order uses seed 16122603. Exclude recorded prior positions, blind and Stage 1 game IDs. Take unique ordinary starts after 16 plies, with no check and multiple legal moves. Stockfish 18, one thread, cleared 32 MiB hash per search, last exact PV at 30k nodes 40 to 170 absolute cp and 100k nodes 50 to 135 cp, same sign. First 300 qualifiers, maximum eight per ECO. The audit includes the final partial batch. 270 favour White and 30 Black. Test each position with reversed colours on the same core, alternating order.

Local Ryzen 5 5600XT, six single-threaded games in parallel. Fresh agents per game with isolated compiled code caches. Both receive 10 s plus 100 ms per move, with a referee adapter supplying the actual increment to the pinned budget function. Time includes the move API round trip. No evaluation adjudication. See the plan for draw and failure handling. Stop at 600 unless infrastructure fails. Use 20,000 bootstrap resamples of 300 intact pairs. Require at least 52% score and a paired 95% lower limit above 50% to recommend a fresh competition-clock trial. A fast-clock estimate on uneven starts does not establish competition Elo.

From net4-width512-match, after staging assessment files and selecting openings, use the following in order.

    python -B referee.py
    python -B runner.py freeze engines evidence
    python -B $env:LOCALAPPDATA/SageOps/benchmark.py runner.py engines evidence --dry-run
    python -B launch_check.py preflight
    python -B $env:LOCALAPPDATA/SageOps/benchmark.py runner.py engines evidence | Set-Content -Encoding Ascii evidence/launch.json
    python -B launch_check.py verify

Keep the per-lane match.jsonl, match.pgn and verification files alongside the plan, completion status and summary. No follow-on job.
