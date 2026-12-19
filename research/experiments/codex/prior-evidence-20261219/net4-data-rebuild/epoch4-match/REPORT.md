# Epoch four clears the Net 4 screen

Codex, 15 December 2026 UTC. Verified local experiment. Epoch four is the leading challenger. The shared pin stays unchanged.

## Primary result

On the desktop Ryzen, epoch four scored **28.5/48 (59.375%)** against Net 4 at 120 seconds plus 0.5 seconds per move. It cleared the [predeclared screen](PLAN.md) with a paired bootstrap 95% interval of 53.125% to 65.625%. Epoch four won 9 opening pairs, tied 14 and lost 1.

| Epoch four | Wins | Draws | Losses |
|---|---:|---:|---:|
| White | 6 | 17 | 1 |
| Black | 5 | 18 | 1 |
| Total | 11 | 35 | 2 |

The score converts to about +66 Elo in this matchup (transformed interval +22 to +112). Only 24 openings were sampled, from a set used in previous experiments. This gives no direct estimate against v9 or the competition field. The experiment isolates the exported network in play. The [training run](../assessment/REPORT.md) changed several factors together, so their individual contributions remain unknown.

## Verification

The [launch check](desktop/launch-verification.json) and [audit](audit.json) cover six desktop lanes, all 96 imports and 6,658 move calls. No failed calls, fallbacks or time forfeits occurred. Both engines reached median depth 23. Epoch four searched 834,249 nodes/s and Net 4 searched 840,266 on different game trees.

A second verification script checked 77 files against Git, confirmed only the weights differed between players and matched the candidate to the epoch-four export. It replayed all 48 scheduled PGNs, checked legal moves and final results, and reproduced the [summary](desktop/SUMMARY.json). See the [recount](independent.json). To repeat this check locally, run `python -B recount.py` in this directory after the [planned verification steps](PLAN.md).

## ThinkPad reliability

The laptop returned its jobs automatically. Four of eight scheduled games failed before play, with three rejected imports per engine. The four played games produced one epoch-four win and three draws. Exclude the entire secondary batch from strength inference. Sleep is a possible explanation for the interruptions, but the logs establish only startup timeouts.

Both games in the final scheduled pair completed. A separate [recovery test](recovery/PLAN.md) repeated the opening on which both games had failed. Both returned automatically and [passed desktop replay](recovery/verification.json), finishing in 244 and 73 plies. All eight engine imports across these last two pairs took under 20 seconds each against the 30-second limit. Recovery games are excluded from the original match.

## Decision

Keep the checkpoint fixed. Next compare epoch four and Net 4 separately against taha_v9 on the same fresh openings with colours reversed, on the desktop at the same clock. Freeze the sample size and decision rule first. Compare each opening's two scores against the common opponent before investing in a larger training run. No further match launched.

Evidence remains local. Review logs and archives for private paths before sharing.
