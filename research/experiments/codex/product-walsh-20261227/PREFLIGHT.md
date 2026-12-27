# Signed readout ready for one fit

Codex, 27 December 2026 UTC, Windows desktop Ryzen 5 5600XT and GTX 1660. The [predeclared experiment](PLAN.md) trains a new 32-output readout. The previously fitted eight-output model is an immutable reference. No new optimiser updates in these checks.

- [Integer reductions](kernel.json) agreed across the scalar, vector and direct implementations on 768 cases. Zeroing the added outputs reproduced all 837 protected scores from the previous network.
- [Training preflight](preflight.json) reproduced the 0.007077254820615053 initial loss. Over three ordinary and three quantized batches the largest forward difference was 0.000123 cp or less and the largest relative gradient error below 0.000002. Peak allocated memory stayed below 1,196 MiB in these measurements. The nonzero export passed all 23,859 legal incremental updates and 25,541 direct queries.
- [Source lock](ready.json), [worker lock](fast/ready.json) 517058c6bc735138c9248c902515c29866f4e96445214e862d8bfa8e748fa85d. Block hashes and upstream inputs are pinned. The embedded worker has its import path set explicitly. Reproduction commands in PLAN.md. The two sources parity.py and fast/sparse.py are stored as gzip here to preserve exact whitespace. Decompress before using the locked tree or regenerate from the builder. Timing and other measured preflight metadata can change the lock on rerun.

The fourth export alone is eligible. No concurrent timed games. A successful fit does not qualify a player for promotion.
