"""Strip the experiment switches. Generate a two-file patch for ee17b4b only."""
from difflib import unified_diff
import json
from build import HERE, ROOT, replace, sha


def sources():
    assert json.loads((HERE/'screen/result.json').read_bytes())['mask'] == 33825
    original = {name:(ROOT/name).read_text(encoding='utf8') for name in ('zsearch.py','zengine.py')}
    s = original['zsearch.py']
    # Only pinned 6.5 settings. No earlier consumers of SS_THR are active.
    s = replace(s, '''    thr = np.int64(0)
    if THREATHIST:
        thr = threat_map(st, side)
        ss[row, SS_THR] = thr
    if CUTCNT:''', '''    if CUTCNT:''')
    anchor = '    prev_pt = ss[row - 1, SS_PT] if ply >= 1 else -1'
    s = replace(s,anchor,'''    # A ready accumulator at this ply already holds both attack maps.
    # Defer the map until after early cutoffs and auxiliary probes.
    thr = np.int64(0)
    if THREATHIST:
        if acc[ply, 0, w1.shape[1]] and acc[ply, 1, w1.shape[1]]:
            thr = np.int64(sets(acc, ply)[8 + (side ^ 1)])
        else:
            thr = threat_map(st, side)
        ss[row, SS_THR] = thr
''' + anchor)
    s = replace(s,'                return tt_score\n\n    if CUTCNT:', '''                    # Learn the pawn context and second continuation at reduced weight.
                    pt = bd[fr] * 120 + to
                    hist_update(pawnhist, np.int64(st[ST_PAWN_KEY]) & 1023, pt, bonus // 2)
                    if ply >= 2 and ss[row - 2, SS_PT] >= 0:
                        hist_update(cont, ss[row - 2, SS_PT], pt, bonus // 2)
                return tt_score

    if CUTCNT:''')
    anchor = '                move_update(history, cont, 0, -1, prev_pt, prev2_pt, pt, bonus)'
    s = replace(s,anchor,anchor+'\n                hist_update(pawnhist, ph, pt, bonus // 2)')
    s = replace(s, '            and ss[row, SS_EVAL] >= beta - 20 * depth + 180',
                '''            and ss[row, SS_EVAL] >= beta - 20 * depth + (
                104 if cut_node and acc[ply, 0, w1.shape[1] + 15] >= 10 else 180
            )''')
    e = replace(original['zengine.py'],'            limit = soft_ms * factor',
                '''            # Move soft time from settled roots to changes in move or score.
            if depth >= 7:
                instability = 0.55 * instability + float(changed)
                if stable >= 5 and abs(score - iter_prev) < 12:
                    factor *= 0.74
                elif instability > 0.45 or abs(score - iter_prev) >= 32:
                    factor *= min(1.6, 1.12 + 0.28 * instability)
            limit = soft_ms * factor''')
    return original, {'zsearch.py':s,'zengine.py':e}


def main():
    original, updated = sources()
    diff = []
    for name, data in updated.items():
        diff.extend(unified_diff(original[name].splitlines(True),data.splitlines(True),
                                 'a/'+name,'b/'+name))
    # Keep the unified diff byte-exact, including context markers on empty lines.
    (HERE/'selected.patch').write_text(''.join(diff),encoding='utf8',newline='\n')
    print(sha(HERE/'selected.patch'))

if __name__ == '__main__':
    main()
