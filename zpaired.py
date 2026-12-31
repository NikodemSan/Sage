"""Signed direct-dot correction and range checks for the packed player."""

import os
from llvmlite import binding
from numba import config
import numpy as np
from netconfig import H, N, ROWS, BYTE, AROWS

PLAIN = os.environ.get("SAGE_PLAIN") == "1"


def _avx2():
    if PLAIN or config.CPU_NAME is not None or config.CPU_FEATURES is not None:
        return False
    try:
        return bool(binding.get_host_cpu_features().get("avx2", False))
    except RuntimeError:  # a failed probe must cost speed, not the game
        return False


AVX2 = _avx2()


def pack(w1, original):
    if (
        w1.shape != (ROWS, H)
        or w1.dtype != np.int16
        or original.shape != (N * (H + 1),)
        or original.dtype != np.int16
    ):
        raise ValueError("unexpected weight layout")
    a = w1[:AROWS].view(np.int8) if BYTE else w1[:AROWS]
    c = w1[AROWS:-1].view(np.int8)
    peak = lambda x: int(np.abs(x.astype(np.int32)).max())
    if (peak(a) + peak(c)) * 32 + peak(w1[-1]) >= 32768:
        raise OverflowError("feature accumulator")
    raw = original.reshape(N, H + 1).astype(np.int64)
    weights = raw[:, :H]
    lanes = np.abs(weights).reshape(N, 2, -1, 2, 8, 2).sum(axis=(2, 5))
    if lanes.max() * 32768 >= 2**31:
        raise OverflowError("output lane range")
    result = np.empty((N, H + 4), np.int16)
    result[:, :H] = weights
    result.view(np.int64)[:, -1] = 32768 * weights.sum(axis=1) + 65025 * raw[:, H]
    return result.ravel()
