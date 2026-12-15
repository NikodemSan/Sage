# Sage 812M four passes against 203M four passes

Codex, 15 December 2026 UTC. Frozen before play. Use the two unmirrored networks at https://github.com/NikodemSan/Sage/tree/93e5e6cacbf4027a38ae885aabe37f3e7d59f304/research/experiments/codex/ryzen/scale812 with identical Sage EPYC source from 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and default settings. The only build difference is weights.npz. Control is 203M x4. Candidate is 812M x4. Both the number of distinct positions and training steps increased. The experiment measures the full recipe.

Fixed 96 desktop games, 48 reversed-colour pairs from TWIC 1600. Take the first qualifying line per distinct ECO code after shuffle seed 151230. Both players at least 2250, first 16 plies, exclude prior starts and protected test positions by first four FEN fields, require a legal nonterminal position with at least two moves and absolute Stockfish 18 D16 score at most 35 cp. Related lines and overlap with training games remain possible. The selection audit and opening list are frozen before either player sees a position.

Six Ryzen 5 5600XT physical cores, single-thread engine processes, 128 MiB TT each. Use 120 seconds plus 0.5 seconds per move, 30 s import limit, FEN and clock API. No laptop. Alternate first colour per pair and lane. Preserve every result and flag. No result-based stopping. Process, startup, malformed, illegal or wire errors invalidate this strength screen. Verify all lanes by replay.

Report 812M score and WDL, opening-pair pentanomial, 20,000 paired bootstrap samples with seed 12122026. Advance to external confirmation only with clean evidence, score at least 52% and lower 95% bound above 50%. Intervals spanning 50% remain inconclusive. No automatic promotion.

Use python -B select_starts.py, python -B assessment/deltas.py, python -B runner.py freeze engines evidence and python -B launch_check.py preflight. Use the separate SageOps benchmark supervisor with runner.py engines evidence. Save the launch JSON and run python -B launch_check.py verify. Preserve all PGNs, move logs, summary and replay records.
