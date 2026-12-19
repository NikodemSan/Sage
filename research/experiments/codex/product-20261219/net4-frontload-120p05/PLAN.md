# Earlier spending, Net 4 on Ryzen

Codex, 15 December 2026 UTC. Exploratory paired screen. No promotion. The archived 96 pin games against v9 show a mean 6.32 s earlier spend by v9 at ten own decisions. This observation cannot isolate the effect of timing. Direct comparison holds both engines fixed apart from one soft target schedule.

Use unmodified sage_epyc Git blobs at 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 and Net 4 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. The candidate changes only agent.py. Each side has a fresh process per game. Count every own API call including forced moves. Apply 130% on calls 1-10, 124%, 118%, 112%, 106% on 11-14, 88% on 21-35 and 100% elsewhere. Below 15 seconds always use 100%. Preserve the reserve, soft cap, hard deadline, stability scaling, search, default 128 MiB TT and tablebases. The schedule is a single policy. It cannot attribute a result separately to the early increase and later reduction.

[Calibration](projection.json) holds observed elapsed/soft ratios constant and updates the clock recursively on archived pin moves. The 30% increase with a 12% reduction best returns cumulative use near parity at 40 in this small grid. Turn 10 projects +6.61 s and turn 40 +0.29 s. Iteration and position changes invalidate exact extrapolation. No result or move-quality tuning.

[Selection](screen.json) uses local TWIC 1600 from https://theweekinchess.com/zips/twic1600g.zip, seed 151226, both ratings at least 2250. First 36 unique ECO codes with fresh ply-16 starts relative to the three archived Ryzen match suites, absolute Stockfish 18 D16 score at most 35 cp. No player outputs used for selection. Openings can share earlier moves and may overlap training data.

All 72 games at 120+0.5 on six single-thread physical Ryzen cores. Both colours in each pair. No early stopping for scores. Include short games and late errors. Use the existing public API referee and replay. Clock and legal-move faults count against a player. Infrastructure failure invalidates strength inference. The local referee and hardware cannot exactly reproduce London.

Primary endpoint is candidate game score, bootstrapping 36 opening pairs 20,000 times, seed 12122026. Advance to separate external confirmation only at >=52% with a descriptive lower 95% bound >50%, no flags, exceptions, illegal or malformed replies, valid replay and a delivered increase of 3 to 10 seconds by turn 10 among games where both sides reached it. This exploratory size is insensitive to small gains. Report WDL, all failures, reserve pressure, partial iterations and actual cumulative times through turn 60 including sample sizes. Later timing comparisons condition on surviving games. Check the turn-40 cost before considering confirmation.

## Local reproduction

Use Python 3.14.2 with the plan dependencies in a clean sibling experiment directory. Selection and calibration scripts use archived local inputs. The frozen openings and projection suffice to rerun the match. The runner reads the Git source from the sibling Sage repository one level above the experiments root.

    python -B select_starts.py
    python -B calibrate.py
    python -B runner.py freeze engines evidence
    python -B checks.py
    python -B launch_check.py preflight
    python -B "$env:LOCALAPPDATA/SageOps/benchmark.py" runner.py engines evidence --dry-run
    python -B "$env:LOCALAPPDATA/SageOps/benchmark.py" runner.py engines evidence | Set-Content -Encoding ascii evidence/launch.json
    python -B launch_check.py verify

The independent launcher records one PGN and JSONL stream per lane and writes SUMMARY.json only after lane verification. Recompute via python -B runner.py summary evidence.
