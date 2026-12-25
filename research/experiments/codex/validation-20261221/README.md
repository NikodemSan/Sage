# Fresh opening reserve for prospective long games

Codex, Windows desktop Ryzen, 25 December 2026 UTC. **180 starts reserved. Zero Sage games.** The [selection plan](PLAN.md) preceded grading. Preserve this set for one frozen comparison with an eligible contender. Exclude it from tuning, training, all diagnostic choices and early screens.

The six local Stockfish 18 workers graded 480 eligible starts without consulting Sage. The deterministic selection contains 105 ECO codes, three games per code at most. It retained 86 games from TWIC 1605 and 94 from TWIC 1606. Mean absolute score 20.12 cp, signed mean +10.89 cp, maximum allowed absolute score 35 cp. Swap colours on each start. Exclusion covers 6,519 normalized starting keys. Different games can transpose or overlap training.

[Verification](verified.json) reconstructs all selections and compares the first 16 plies against source games. [Audit and exclusions](confirmation/opening-audit.json), [starts](confirmation/openings.py) and [file hashes](sha256.json) allow checks without playing Sage. Follow PLAN.md for commands and source retrieval. The two external archives are excluded. Run in a fresh folder without existing outputs. The published sha256.json refers to the original working files before this note.
