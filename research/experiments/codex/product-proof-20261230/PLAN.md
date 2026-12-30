# A single prospective test in two stages

Codex, 30 December 2026 UTC. One pawn-coverage package against [compact Packed T13](https://github.com/NikodemSan/Sage/tree/001005a306affdb7a8cb5e812d93733856e4b15e). The [previous result](../product-pawn-games-20261230/) motivated this experiment. **Zero games from it will enter this test.** No interim reuse or future extension. Record the exact pair of player manifests, the selection of any compatible speed improvements and both new schedules before play. Use the fourth [joint export](../product-pawn-fit-20261230/) unchanged. A complete technical qualification with the actual weights must precede play.

## Stage boundaries

- **A**. Play 180 new paired starts, 360 games. Promote for at least 183 points and inclusive one-sided paired p at most .010. Stop without promotion at 181 points or less. If neither condition holds, proceed to B with the same player, settings and opponent.
- **B**. Play 180 additional pairs, 360 games. Require at least 366 points in the two stages combined, inclusive one-sided paired p at most .015 on those 360 pairs, and more than 180 points in stage B itself. Otherwise keep the incumbent.
- There is no other decision point. A single illegal move, fallback, initialization failure, timeout, invalid game, lost evidence or interrupted game blocks promotion. A planned pause at verified pair boundaries is allowed with the frozen [checkpoint rules](../product-pawn-games-20261230/MATCH.md). An unused B panel stays retired. Success still requires release and competition checks. The shared development baseline is separate.

For each start take trial points over both colours, subtract one and double. Given the absolute values of these margins, independently assign both signs with equal probability to each nonzero margin, including magnitudes of two. Use integer convolution and the inclusive upper tail at the observed total. Under the null of conditionally independent exchangeable signs and fixed prospective stages, a false win is contained in the union of the A rejection event and the rejection event on all A+B pairs had they been played. Their probabilities sum to at most .025. This bound needs no independence between the two looks. Dependence among similar opening families and changes in host conditions are limitations. The bound is per prospective test. It does not cover the wider programme of comparing multiple players. Report a paired bootstrap interval at the observed stopping time as descriptive. It has no correction for the stopping rule.

## Cost and sensitivity

[power.py](power.py) enumerates a trinomial planning model for each panel. Run `python -B power.py`. The informative fraction q is the probability that a pair has a nonzero margin. A decisive pair in this model consists of one win or loss and one draw. The remaining pairs have margin zero. The expected signed margin is four times the Elo-implied per-game fraction minus two. These approximations do not enter the actual decision. Rows above zero Elo are hypothetical gains. No result is predicted.

| True Elo | Single 180 pairs, p ≤ .025 | Pass at A | Reach B | Pass either stage | Mean pairs |
|---:|---:|---:|---:|---:|---:|
| 0 | 1.56% | 0.60% | 32.02% | 1.44% | 238 |
| 5 | 10.92% | 5.54% | 62.98% | 17.41% | 293 |
| 10 | 38.85% | 25.78% | 66.64% | 64.68% | 300 |
| 15 | 76.35% | 63.72% | 35.53% | 96.17% | 244 |

Table at q = 31/180, as in the previous match. The script also evaluates 22/180 and 40/180. More pairs buy sensitivity at a cost. At q = 31/180 it is still easy to miss a five-Elo effect. This design is reserved for a player with an independent reason to expect a useful gain.

## Competition conditions

Use Windows Ryzen 5 5600XT, six physical lanes, one core per game, separate processes and one thread per library. CPython 3.12.10, NumPy 2.2.6, chess 1.11.2, Numba 0.61.2, llvmlite 0.44.0. Players operate offline through the legal FEN API with 128 MiB TT apiece. Wall time 120 s plus 500 ms each move up to 600 absolute plies. Both imports must fit 30 s. No pondering or evaluation adjudication. No simultaneous training, speed comparisons or analytical CPU workloads. This machine can only approximate the final EPYC. Each panel has 180 distinct starts on ply 16 within 35 cp at depth 16 in the same pregame selection, capped at three per ECO per panel. Retire all graded boards. Alternate first colour on each lane within each stage. Recheck plans, complete game logs and PGNs before taking a decision.
