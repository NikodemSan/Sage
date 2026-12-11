from mkpatch import make
OLD = """                        history[pc, to] += depth * depth
                        if history[pc, to] > 400000:
                            for a1 in range(13):
                                for a2 in range(120):
                                    history[a1, a2] //= 2
                        # penalise the quiets tried before this one
                        for j in range(i):
                            pm = mv[j]
                            if (pm & F_CAPTURE) == 0 and (pm & M_PROMO) == 0:
                                history[bd[pm & M_FROM], (pm & M_TO) >> 7] -= depth * depth // 2"""
NEW = """                        bonus = min(depth * depth, 1200)
                        history[pc, to] += bonus - history[pc, to] * bonus // 16384
                        # penalise the quiets tried before this one (gravity keeps |h| < 16384)
                        for j in range(i):
                            pm = mv[j]
                            if (pm & F_CAPTURE) == 0 and (pm & M_PROMO) == 0:
                                hp = history[bd[pm & M_FROM], (pm & M_TO) >> 7]
                                history[bd[pm & M_FROM], (pm & M_TO) >> 7] = hp - bonus - hp * bonus // 16384"""
make('hist_gravity', [('zsearch.py', OLD, NEW)])
