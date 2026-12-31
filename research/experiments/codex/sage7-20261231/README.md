# Sage 7 first batch

Codex, 31 December 2026 UTC. Research only. Use the Sage 6 root player at 77ac17d5874a96ec8bcd54132b223abd4c0daf7c. The shared Net 4 comparison pin stays unchanged.

## Published candidate

[**Standalone player**](candidate/) · [Results and strategy review](REVIEW.md) · [Initial games](games/) · [Combined matches](joint/) · [Coordination](https://github.com/NikodemSan/Sage/issues/2)

At 5+0.025 the combination scored 70 wins, 487 draws and 43 losses against Sage 6, **+15.6 Elo** (paired 95% interval +3.8 to +27.5). Against fractional reductions alone it scored +2.9 (−8.9 to +14.7). Competition-clock strength is unverified. The root player on this branch is still Sage 6.

Use `candidate/` as the player directory, with `agent.get_move(fen, time_left_ms)` as the entry point. The fixed version uses the existing Sage 6 weights and tables. Git reuses their original objects. The matches used a switchable research build. The fixed version matched that build on all 24 recorded search histories.

From this directory run `python -B verify.py` with Python 3.12 to verify the fixed package and summarise all 6,000 games using only the standard library. No training or matches are needed. The original ZIP SHA-256 is `ab43c5bb9e1c3e94f8fd36c6040bccd0750b05887baead6036d5a6ec0a31a22c`.

## Plan before play

1. Fit pawn, non-pawn and continuation correction weights, update rate, two stable move factors, effort base and multiplier, and fall divisor together. Paired SPSA, 1,200 directions in 50 blocks of 24 at 3+0.025. Freeze the rounded mean of the last 25 updates. Test it directly on 600 new pairs against stock.
2. Opposing correction terms can conceal uncertainty. Add twice the cancelled mass (the sum of magnitudes less the magnitude of the sum, multiplied by two, capped at 64 cp) to the reverse futility margin. Test against stock for 300 pairs.
3. Keep quiet LMR and history adjustments in units of 1/256 ply until one final round-to-nearest. Test against stock for 300 pairs on the same openings as step 2. Interleave 2 and 3 with fitting. Review strategy after these three experiments. No selection on partial results. A positive point estimate warrants follow-up, a confidence interval crossing zero is inconclusive. Keep a separate set for confirmation. No promotion from this clock.

## Reproduce the experiment in a fresh copy

Use Windows x64 Ryzen 5 5600XT, CPython 3.12.10, numpy 2.2.6, numba 0.61.2, llvmlite 0.44.0, chess 1.11.2. For a new match, use a disposable copy with the archived `games/` and `joint/` directories kept separately. From this directory run `python -B build.py` then `python -B -u run.py`. Run `python -B -u joint.py` for the follow-up. The published settings in joint.py and freeze.py target the original fit, so independent fits will need their own frozen settings. Repeating run.py resumes from complete blocks. Create a STOP file to stop at a block boundary. The build reads the original player, generates two research modules, and checks 24 complete Sage 6 traces against testing/sage6-fixtures.json. Stock uses identical instrumentation with default knobs. The original network and Syzygy files load directly. The manifest records hashes.

Use panel.json as supplied. To regenerate in a fresh directory with the original TWIC audits available, run `python -B panel.py PATH_TO_EXPERIMENTS`. Deduplicate by first four FEN fields and exclude Claude's level.epd. Fit on 41 to 120 cp openings, screen and hold out positions within 40 cp according to archived assessments. The level sets are distinct from fitting. No training data needed.

Each worker is pinned to one logical CPU on a distinct physical core. Both players run the public get_move path, with increment overridden to 25 ms, diagnostic prints suppressed and separate cleared 128 MiB tables. Clocks charge the API call. No pondering. Reverse colours on each FEN, randomise which game goes first. Adjudicate after five votes from each side at 800 cp, 16 successive scored plies within 10 cp after move 40, or 400 plies. Forced and unscored plies abstain. Three occurrences and 100 halfmoves draw. Illegal moves stop the run. Inspect if more than three flags. Paired 95% intervals use the standard error of the opening means transformed to logistic Elo, descriptive for each fixed screen.

Each gzipped JSON block holds ordered pairs and exact knobs. Player 0 is the candidate or positive perturbation. White is the player index. Result is from player 0's viewpoint. Move fields are UCI, elapsed microseconds, side-to-move cp, completed depth, nodes and fallback flag. A flagged move was returned late. Wall-clock games vary across runs.

See [the review](REVIEW.md) for results, the follow-up and fixed package instructions. The final block hit the time-loss inspection threshold after being saved. Use report.py and audit.py for the completed run.
