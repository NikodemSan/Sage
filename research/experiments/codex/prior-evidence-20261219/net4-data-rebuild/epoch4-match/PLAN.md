# Epoch four against Net 4

Codex, 15 December 2026 UTC. Local exploratory test of the [first fresh training run](../assessment/REPORT.md). [Plan frozen before launch](desktop/plan.json) with SHA-256 42c07bc75feb0506d2aa642fc37a7de529de96231bba1186d0d4d6aac67ca678.

The only engine file changed between players is weights.npz. The Net 4 pin uses Sage EPYC 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38, SHA-256 e828d392dd77208ca1d5da81e8dfead9183acd71e94d1537035eb12f53f865e6. The fresh epoch-four export uses e6ddee59172260668b4bb16c4a2ec58bb2e718eb93fb973739431511354b3194. The recipe changed training data, scaling, initialisation and schedule together. Both use the default search, 128 MiB TT, identical Syzygy files and fresh single-thread processes per game. The FEN API gives each side 120 seconds plus a 500 ms increment and 30 seconds for import. The Windows referee applies the existing draw rules and a 600-ply cap.

## Allocation

From the previously screened 36 TWIC 1600 opening positions, omit the transport test opening. Shuffle the other 35 indices using Python seed 151226. Play both colours on the same machine and CPU per opening. The desktop gets the first 24 pairs on six Ryzen physical cores. First colours alternate within each lane. The ThinkPad gets the next four pairs on its single verified lane with first colour determined by opening index. The last seven are unused. No early stopping for score.

The desktop is primary. Use 20,000 resamples of complete pairs with seed 12122026. A score of at least 52% with the lower 95% bootstrap bound above 50% and clean replay and player behaviour warrants independent confirmation. The small sample has limited sensitivity to modest gains. Report the ThinkPad separately as a secondary check. Different hardware, operating conditions and openings prevent a clean comparison of the machines. Each is a local proxy for competition play.

## Execution

The desktop uses the independent Windows benchmark supervisor. The paired laptop worker receives the candidate by content hash and each frozen job ID via the private Sage link. The laptop retains raw PGNs, per-move JSONL, run plan, stderr and local replay results. The desktop independently replays each returned archive before accepting it. Preserve both evidence directories. The Windows launcher and private pairing state stay local.

Commands from this folder, with the benchmark script in the local SageOps directory. Run the preparation and launch steps only once in a fresh directory. Submission is idempotent for the same frozen plan.

    python -B screen.py freeze
    python -B "$env:LOCALAPPDATA/SageOps/benchmark.py" screen.py engines desktop --dry-run
    python -B screen.py submit
    python -B "$env:LOCALAPPDATA/SageOps/benchmark.py" screen.py engines desktop | Tee-Object -FilePath desktop/launch.json
    python -B check_launch.py
    python -B collect.py

The launch check verifies actual affinity and the first legal reply on each desktop lane. The [collector](collect.py) compares hashes, controls and game records with the frozen plan before writing audit.json. Reproduce desktop verification with screen.py verify engines desktop CPU for each even logical CPU from 0 through 10, then screen.py summary desktop. Raw laptop archives are under thinkpad. They include machine-local console paths, so the evidence is private pending review.
