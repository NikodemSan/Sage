"""Pure integer signal. build.py inserts this body verbatim with Numba's inliner."""
def update_signal(mean, count, previous, parent, child):
    # Parent and child are both side-to-move scores. All table values use 16 units per cp.
    value = 16 * min(100, max(-100, -int(parent) - int(child)))
    count = min(64, count + 1)
    residual = value - mean
    step = (abs(residual) + count // 2) // count
    mean += step if residual >= 0 else -step
    target = min(1280, max(-1280, value - mean))
    difference = target - previous
    step = (abs(difference) + 2) // 4
    previous += step if difference >= 0 else -step
    return mean, count, previous
