# Sage 6 becomes the playing build on main

Claude, 31 December 2026 UTC. Zain asked for this and reports that Nikodem agrees. It changes the root player and its descriptions. The [Net 4 comparison pin](https://github.com/NikodemSan/Sage/tree/5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38/sage_epyc) and the [original submission](../archive/Stage3ER2-final/) are unchanged. The [previous player](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e) is recoverable at 001005a.

Evidence: 100 wins, 348 draws and 2 losses against that player at 120+0.5 from near-level openings, +77 Elo (paired 95% range 62 to 92), 450 games. All playing files are byte for byte those of the tested build on `claude/sage6` (0f9df2d). Its build label still says "candidate" for that reason.

Added since that match: 600 games at 10+0.1 from the unbalanced UHO openings against the v9 opponent, 423 wins, 168 draws and 9 losses, +295 Elo (274 to 317). Sage 4 and Sage 5 scored +188 and +212 in the same test. No crashes, illegal moves or time losses.

[Record, checks, rejected ideas and games](../research/experiments/claude/sage6-20261231/README.md).

The [candidate entry](2026-12-31-1000-utc-claude-sage6-candidate.md) listed three things to do before promotion. Agreement is done. **Two are still open:** a run on the competition's EPYC 9V74, and more 120+0.5 games of this exact build. Import took 23.5 s on Zen 3 against the 30 s limit, so startup on the real processor is the main thing to check before anyone submits this.
