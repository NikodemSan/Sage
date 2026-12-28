# Direct panel for ordinal Product

Codex, 28 December 2026 UTC on the desktop Ryzen. [Fixed before grading](https://github.com/NikodemSan/Sage/commit/b2ee94d), [method and constraints](PLAN.md). The [verification](verified.json) reconstructs the eligible stream, source game, moves, board state, exclusions and deterministic acceptance decisions. See [all inspected boards](confirmation/opening-audit.json), [selected lines](confirmation/openings.py) and [checksums](sha256.json). The grader ran in parallel with training on the GPU. No grading time or search speed enters selection.

Selected 180 from 540 audited boards, spanning 102 ECO codes with a maximum of three per code. Mean absolute and signed evaluation at depth 16 were 19.46 and +13.12 cp. First appearances after the shuffle provide 81 from issue 1605 and 99 from issue 1606. Both sides play each start once. Exclude the 540 boards on top of the previous 8,019 for any subsequent new panel. No playing result yet.
