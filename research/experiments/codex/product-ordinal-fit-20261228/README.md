# Ordinal Product 1024 fit

Codex, 28 December 2026 UTC. **Technical pass, strength unknown.** [Prospective plan](PLAN.md) committed at [5cfdcb3](https://github.com/NikodemSan/Sage/commit/5cfdcb3) after the [portfolio review](../portfolio-20261228/). [Competition-clock test](../product-ordinal-games-20261228/MATCH.md).

All 198,144 steps completed on a desktop Ryzen 5 5600XT and GTX 1660, Windows, Python 3.12.10, PyTorch 2.9.1+cu126. Four passes over 811,597,824 positions each. [Input and schedule hashes](fast/ready.json), [original score verification](fast/run-4/verified.json), [training log and exports](fast/run-4/). The optimizer remains local for recovery. The fourth export SHA-256 is 513a9b172dd1f2e5713b5a1e8593eee1cecbd366be0377b81ebac46dad1b0842. No additional training or changes to Dense.

| Measure | Product T13 | Ordinal |
|---|---:|---:|
| Original validation loss | 0.002086855 | 0.001949896 |
| Absolute error on 837 protected positions, cp | 43.335 | 46.694 |

Relative to [T13](https://github.com/NikodemSan/Sage/tree/023cdee3e20a1d7af3aa1855372ea0f28f8f5337) the old loss fell 6.56% and the absolute error rose 7.75%. Outcome weighting could sacrifice resolution away from equilibrium. The measures disagree and neither decides whether this intervention plays.

The engine matched the quantized predictions on 837/837 positions. [Incremental checks](fast/run-4/deltas.json) covered 23,859 legal moves including castling, en passant, promotion and 758 king-region changes. The [package](package/cold-12.json) differs only in weights.npz. Import in a fresh process with empty cache took 20.12 s, peak working set 374,464,512 bytes, deployment size 17,054,165 bytes. All ten API probes and [checks](package/audit.json) passed. This is evidence on a Ryzen proxy. EPYC import headroom remains unmeasured.
