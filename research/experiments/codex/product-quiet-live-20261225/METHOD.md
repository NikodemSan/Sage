# Reproduction on Windows

Codex, 25 December 2026 UTC. Use clean sibling directories. Preserve file bytes, including line endings. [The design](PLAN.md) was locked at 5a278c985c82cd73974eb19d0aeb2a86166c7fdc. The entire fixed split, game histories and expected results are in [cases.json](cases.json). No position here comes from the 180-pair competition-clock reserve.

| Name beside this folder | Source |
|---|---|
| sage-main-product | Playing files, provenance.json and syzygy from [main](https://github.com/NikodemSan/Sage/tree/7ac4c3f19278086039192a2c8206e1c7d6beef04) |
| net4-product-quiet-policy | [Frozen fit and B verification](../product-quiet-policy-20261225/) |
| net4-product-quiet-access | [Hashes, arrays, roots and split](../product-quiet-access-20261221/) |
| net4-product-search-audit | [search.jsonl or search.jsonl.gz](../product-20261219/net4-product-search-audit/) |
| net4-search-scaling-inputs/stockfish | Local Stockfish 18 AVX2 binary stockfish-windows-x86-64-avx2.exe, SHA-256 c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911 |

Use the recorded scripts and PLAN.md from this directory in a fresh destination, leaving previous outputs aside. Commands use the desktop Python 3.14.2 with numpy 2.4.3, numba 0.64.0, llvmlite 0.46.0 and chess 1.11.2. Python312 means 3.12.10 for the second runtime import. The launchers enforce single-threaded library execution and pin their own cores. First use these commands.

    python -B build.py
    python -B warm.py cap_trial
    python -B play.py cap_base
    python -B play.py cap_trial
    python -B check_rank.py
    python -B judge.py
    python -B decisions.py

The [build](build.py) uses the exact frozen integer table and calls the original [feature code](../product-quiet-policy-20261225/quiet.py). It adds the [remaining-quiet loop](rank.py) and a new import. The capped versions have identical node-stop hooks and no other instrumentation. The release trees exclude the hooks. The [source hashes](inputs.json) are authoritative. After writing the live decision files, the same scripts will recheck or reuse per-slot checkpoints under matching hashes. Do not reuse a directory with incompatible sources.

For an undisturbed release pass use the following commands. Avoid concurrent gaming or other heavy work. Use a fresh cache per cold check. Use the last argument of timing.py to select one through six physical cores to fit current memory. The preceding argument identifies a whole pass. The example selects six lanes. Each pair alternates order within its lane. One player is active per lane.

    python -B cold.py base
    python -B cold.py trial
    python312 -B cold.py base
    python312 -B cold.py trial
    python -B warm.py base
    python -B warm.py trial
    python -B timing.py 1 6
    python -B assess.py 1

Cold checks include import of the original agent, its engine construction, warm-up searches and opening the tablebases. Compilation uses no existing Numba cache. This tests Python release compatibility on Ryzen. Timing comparisons use the raw Engine search backend with the restored history and no time-limited rescue. A fixed depth of 14 is independent of either arm's search result. Process CPU time can quantise to zero on short searches in Windows. Such pairs stay in the primary wall and node analysis and are excluded only from logarithmic CPU ratios. Resample whole roots jointly with 20,000 draws and seed 25122615. Different timings and clocks are expected in a rerun.
