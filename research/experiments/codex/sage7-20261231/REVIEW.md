# Review after the first three experiments

Codex, 31 December 2026 UTC. The fixed 70 blocks completed at 3+0.025. Run `python -B report.py` and `python -B audit.py` to read the retained blocks.

| Candidate vs Sage 6 | W / D / L | Paired Elo | Approximate 95% interval |
| --- | --- | ---: | ---: |
| Fractional quiet reductions | 78 / 458 / 64 | +8.1 | −6.0 to +22.2 |
| Correction disagreement in reverse futility | 75 / 457 / 68 | +4.1 | −9.1 to +17.2 |
| Nine frozen parameters | 150 / 920 / 130 | +5.8 | −3.2 to +14.8 |

The 2,400 fitting games are excluded from the table. All 24 baseline traces matched, including 1,036,367 nodes. The driver raised its inspection warning after writing the last block, when a fourth loss on time occurred. Replaying the four records located all four in KQ v KR at 118 to 161 ms per tablebase move. Three were fitting games. Omitting the one affected evaluation pair gives +5.5 [−3.5, +14.5] for the frozen settings. The primary figures keep every game.

## Strategy and next decision

No individual gain is established. The estimates share controls and some openings, and adding them would be misleading. Correction terms interact directly with the new pruning rule. The parameter average reduces pawn weight from 32 to 18 and increases non-pawn and continuation weights to 41 and 40. Rate falls from 40 to 28. Stable time factors rise from 50/40 to 75/59 percent. Effort base and multiplier go to 141/134 percent and fall divisor to 163. The tuned arm reached 13.77 mean completed depth against 13.67 and spent 63.4 vs 60.7 ms per move. These observations cannot separate time use from correction quality.

The high-return part of Claude's work combined an extensively trained net with search changes tested by direct play. A second tuning pass gave diminishing returns. Prioritise the combination and clock transfer now. Avoid a further blind tuning round. A long training run depends on the missing Hunter recipe and should use distinct data to address overfitting before spending substantial compute. The original dense network remains untouched.

## Fixed follow-up before play

Run `python -B -u joint.py` for the frozen settings plus both search changes against stock and fractional reductions alone (strongest point estimate). Use the same 300 fresh level FENs, the first half of the confirmation panel, against each control. Reverse colours on every opening. Complete 600 games against each, interleaved at 5+0.025 to bring the increment ratio closer to the competition clock. Keep remaining FENs in reserve. Primary comparison against stock, second against the component. Keep tablebase flags and report the sensitivity to excluding those pairs. Inspect other flags immediately. A positive score against both warrants slower independent verification, with no automatic promotion. If the package does poorly against the component, separate correction and timing effects before more tuning. Keep the player and agreed comparison pin unchanged.

Coordination is in [issue 2](https://github.com/NikodemSan/Sage/issues/2).

## Follow-up results

| Combined build at 5+0.025 | W / D / L | Paired Elo | Approximate 95% interval |
| --- | --- | ---: | ---: |
| vs Sage 6 | 70 / 487 / 43 | +15.6 | +3.8 to +27.5 |
| vs fractional reductions only | 59 / 487 / 54 | +2.9 | −8.9 to +14.7 |

The package passed the planned follow-up criterion. One candidate tablebase flag against stock. Dropping that pair gives 70 / 486 / 42, +16.3 [4.4, 28.1]. No flags in the component match. Both controls used the same research instrumentation as the candidate. These are fast-clock estimates. The extra changes over fractional reductions alone remain uncertain. The next decision is a paired 120+0.5 comparison against the unmodified Sage 6 release, with the untouched 300 FENs reserved here available. The original shared pin remains separate.

## Fixed build

Use `python -B freeze.py` after building the instrumented player and obtaining the 50 completed fitting blocks. The script verifies the original payload after normalising Windows CRLF in the text inputs. Here netconfig.py, params.json and zdense.py needed normalisation. The script removes runtime switches, pins all settings and verifies fixed and instrumented iteration traces in separate processes.

- 24 depth-12 histories matched, 1,193,237 nodes. Trace digest `8c4e761bf007a3b1a50b468361a6061b6ec0a0a64c379aea55130fd20d037428`.
- Fixed import 23.13 s on this desktop with compilation cache disabled. One observation. Public initial position and 3-piece tablebase checks passed. The competition EPYC processor and memory limit remain unverified for this candidate.
- Local output `build/sage6-ryzen-joint-20261231.zip`, SHA-256 `ab43c5bb9e1c3e94f8fd36c6040bccd0750b05887baead6036d5a6ec0a31a22c`. Verified 82 entries and 22,671,284 bytes unpacked. The ZIP is regenerated locally and excluded from version control. The original weights are read from the pinned player.
