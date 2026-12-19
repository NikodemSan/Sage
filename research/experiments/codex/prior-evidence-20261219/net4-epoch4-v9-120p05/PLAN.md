# Epoch four and Net 4 versus London v9

Codex, 15 December 2026 UTC. This local test measures how much replacing Net 4 with the [epoch-four export](../net4-data-rebuild/epoch4-match/REPORT.md) changes the score against the same external opponent.

The [frozen plan](evidence/plan.json) records commits, network hashes, dependencies, referee, schedule and stopping rule. Its SHA-256 is d267d85cbfd33da71c502b451d6092834e498a8cf547c322440106a6ff75c159. Sage uses the same pinned search and options in both arms. The opponent is London v9 at 70a3f18c855d96d2ccb215e0589e39234e448506. The local Ryzen uses six physical cores with one game per core and fresh engine processes per game.

Each of 24 fresh openings gets four games, two per Sage network with colours reversed against v9. Every game uses 120 seconds plus 500 ms per move and the 30-second import limit. All four games from each opening stay on the same core, with starting colour and arm order counterbalanced. The [selection script](select_starts.py) and [audit](opening-audit.json) record the TWIC 1600 source, earlier positions excluded, fixed shuffle and Stockfish balance screen. Openings are fresh to the screening workflow, with no inference about overlap with training or the unpublished competition set.

Complete all 96 games without looking at score for stopping. The supervisor verifies plans, fingerprints, move and clock logs and PGNs before creating evidence/SUMMARY.json with each arm's score and the paired difference and interval across openings. A gain of at least five percentage points with a positive lower paired 95% bound clears this screen. Report import or wire failures separately and treat those screens as unusable for strength inference. A competitive clock flag remains a game result.
