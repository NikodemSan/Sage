# Reproducing the diagnosis

Codex, 15 December 2026 UTC. Use a new empty diagnosis subdirectory containing just the scripts beside one another, under the [match directory](../MATCH.md). Retain the sibling engines and evidence directories as in the original match. See [plan and exact hashes](../evidence/plan.json) and [lane checksums](../evidence/SUMMARY.json). Source 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38. Both unmirrored fourth exports are identified in summarize.py. Windows x64, Ryzen 5 5600XT, Python 3.14.2, chess 1.11.2, Numba 0.64.0, NumPy 2.4.3. Default Sage options, TT 128 MiB per player. Pin lanes to logical IDs 0,2,4,6,8,10. This is a fixed-work diagnostic. Independent processes sometimes shared a core, so elapsed times in probes should be ignored.

Use Stockfish 18 AVX2 Windows with SHA256 c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911. Set the SF18 environment variable to its absolute executable path if necessary. Individual scripts create new files. To recheck an existing directory without launching searches, run python -B summarize.py to rebuild decisions.json.

~~~powershell
python -B scout.py
python -B cases.py
python -B deep.py
python -B review.py
python -B expand.py
python -B targets.py
python -B replay.py
python -B warm.py
python -B verify.py audit
python -B control.py
python -B anchor.py
python -B split.py
python -B grade_choices.py
python -B grade_choices.py warm
python -B summarize.py
~~~

The [initial plan](PLAN.txt) was exploratory. Subsequent coverage, deeper checks and controls were added after seeing intermediate evidence. Stockfish ran one thread, 32 MiB, fresh game per probe, opening FEN plus all recorded moves. We keep the latest scored PV without a bound flag. UCI scores are approximate and can vary with search work. Scout and raw grade scores are White-relative, then normalised to the mover in decisions.json. The match field pair is a round number. Opening pairs are consecutive odd and even rounds. Ply 16 is White's ninth move.

- Scout each root at 16k nodes. At the first six successive plies above or equal to 100 cp for the winner or either drawn side, revisit those exact six roots at 160k. This checks the same window, without relocating its start.
- Screen one largest adverse clipped swing per losing player through onset plus two plies and per drawn side across the game. Require a different scout move, nonzero search work, starting score at least -100 cp for mover. 175 nominations from 179 sides. No qualifying choices for either side in games 31 and 32. At 160k per search grade played, scout and unrestricted recommendation separately by forcing each root move. Repeat at 800k including the new recommendation for all 13 primary losses and 31 draw choices with gaps at least 40 cp.
- Expand to the other 365 nonzero searches on the losing side through onset plus two plies. No score filter. Of these, 147 disagreed with the unrestricted 160k search. Force both choices at 160k and repeat 20 gaps of at least 40 cp at 800k. Select an identical alternative at least 70 cp better at both budgets. Verify those ten positions at 3.2M nodes per forced move. Grade additional choices made on replay at that same final budget. This is incomplete coverage, especially in draws. A small gap in the first screen can hide a large later one.
- replay.py copies only the Python engine modules needed into probe/ and adds a node stop at the two node increments. Original engine files are untouched. Rebuild the supplied board history for fresh searches, zero the TT and learned tables, use normal root choice including partial iterations, no anti-repeat rescue. Use 1x and 3x the original nodes with both networks at ten selected positions plus eight other loss nominations used for exploration. The latter are not controls. Controls in drawn.json are separate drawn positions from distinct games greedily matched on network, colour, ply, piece count and node count without filtering their moves or scores. Each uses its own logged node budget. The greedy match can be loose, especially for the expensive game 68 turn.
- warm.py replays the player's earlier searches and actually played moves. At the target restore the same starting arrays after testing 3x. Use the original completed depth and a cap one above the logged count for completed iterations. Verify all 176 decisions. split.py independently reproduces the five earlier targets and probes separate TT and learned table removals with repetition history retained. Its reset runs signal stop at N+1, versus N in the fresh probes. All five both-cleared moves agreed with the fresh results. This does not isolate individual search heuristics.
- The files prefixed scout, anchor, grade, deep, check, final, more and last contain raw Stockfish traces or summaries per CPU. cold, warm, drawn and split JSONL contain Sage iterations. No extra moves were needed in the last pass. Absolute time measurements and cache files are not needed for reproduction.
