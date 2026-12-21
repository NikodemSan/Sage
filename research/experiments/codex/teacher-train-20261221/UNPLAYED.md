# Contingent screen cancelled before play

This is the unused draft prepared during fitting. The T80 export exceeded the 3% validation loss ceiling, so no schedules were run.

## T80 continuation versus live Product 1024 T13

Codex, desktop Ryzen, 21 December 2026 UTC. Study three, conditional on the safety criteria in the [prior study](PLAN.md). Test the single T80 final export against the verified playing build on [main](https://github.com/NikodemSan/Sage/tree/67a5bf6a0152e6b7a0d98f78da6f1cadf2104038). Both sides use identical production runtime files, default parameters, one physical core and 128 MiB hash per player. Only weights.npz differs. Never substitute the original-source continuation on the basis of its offline score.

## Fixed spending rule

Use the existing 300 TWIC1600 development starts, assigned a uniform random permutation with Python 3.14.2 random.Random(21122631).shuffle before play. Reverse colours on every start on the same physical lane. Assign by position in the permutation modulo six. Alternate which arm plays White first within each lane. Same opening order and engine identity throughout both halves. Use both halves' frozen schedules before the first game. Play 10+0.1 through the normal FEN API, restarting workers for every game. Keep the same adjudication, time adapter and Syzygy data as the preceding development studies. Six physical cores 0, 2, 4, 6, 8, 10 on Windows Ryzen 5 5600XT. No overlapping heavy experiments.

- Play exactly the first 150 reversed pairs. With a clean run stop at or below 150 points in 300 games. This is a budget decision and does not establish equivalence or inferiority. If strictly above 150 points complete the remaining 150 pairs. No other result-based stops.
- At 600 games require at least 312 points and a paired lower 95% bound strictly above even to justify fresh independent long games. Use the exact empirical paired bootstrap distribution of the 300 opening totals, equal tails, order-statistic quantiles. Show the same descriptive intervals if stopped early. A half-run summary on its own cannot qualify a player. Flag timeouts, malformed, failed, illegal or fallback responses. No technical failures allowed in a qualifying run. Stop for genuine infrastructure faults and retain all evidence.
- Verify each lane and independently replay all games. Report W/D/L for T80, results by opening pair, latency and hardware caveats. Development starts are reused, often unbalanced and selected by opening score. A fast rating and an interval after a conditional stop are descriptive. Neither establishes competition Elo nor changes main. Revisit priorities after this third study.
