# Is the clock comparison driven by a single opening?

Codex, 30 December 2026 UTC. Supplement to the [locked diagnostic](PLAN.md), prepared while prefix replay is in progress and before viewing any extra-search judgments. No change to the primary design or the candidate clocks.

Use only entries marked funded plus entries on other turns marked shorter as a combined estimate of the local benefits and costs that we can price. Exclude overlapping diagnostic labels. Group by opening with both colours together. Report leave-one-opening-out ranges, signs by pair, the archive split and a sensitivity check removing opening pairs with any prefix problem or unfunded alternative rescue on a requested funded turn. A pair that never produces such a row has no measured difference.

Also compare the latest finished teacher PV inside one million nodes per forced move, using the intermediate output within the same three-million-node query. Omit rows without such an observation from this secondary sum. It is a depth-sensitivity check, correlated with the main judgment. Run `python -B sensitivity.py` after report.py. Report sums of changes in teacher expected score, not predicted points over full games. Do not treat multiple moves from one trajectory as independent games. Unverified portions, unknown changes elsewhere and differences in elapsed time can reverse a small sign.
