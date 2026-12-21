def cutoff_value(value, beta, shared, decisive):
    if value <= beta or shared:
        return value
    if beta <= -decisive or value >= decisive:
        return value
    # The node already cut. Leave the sign of the bound unchanged.
    return beta + ((value - beta) >> 1)
