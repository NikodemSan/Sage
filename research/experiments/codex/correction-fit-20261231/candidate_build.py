"""Distil the frozen choice to a small, directly applicable diff against d2d608d."""
from build import HERE, ROOT, NET, sha, save, replace
import difflib, json

def generate():
    assert sha(ROOT/'weights.npz')==NET
    assert sha(HERE/'openings.json')=='4670fe5ffffbddc7324c2838a537f20228638962ae0a86be2239370e1d5131cd'
    w=json.loads((HERE/'chosen.json').read_bytes())['weights']
    assert not any(w[k] for k in ('major','kings','heavy','threats','both'))
    original=(ROOT/'zsearch.py').read_text('utf8')
    s=replace(original,'    CORR_MODE=0,','    CORR_MODE=0,\n    CORR_FIT=1,  # set to zero to restore the stock correction model')
    start=s.index('    v = corr[side, pkey & (CORR_SIZE - 1)] * CORR_PAWN_W')
    end=s.index('    v = raw + v // CORR_LIM',start)
    lines=['    # Weights fitted to quiet, fresh depth-eight searches. The indices are',
           '    # relative to the side to move. The histories themselves stay colour-specific.',
           '    i = pkey & (CORR_SIZE - 1)',
           '    us = piece_key(st, side)',
           '    them = piece_key(st, side ^ 1)',
           '    v = np.int64(0)']
    for name,value in [('pawn','corr[side, i]'),('us','corrnp[side, side, us]'),
                       ('them','corrnp[side ^ 1, side, them]'),('opp_pawn','corr[side ^ 1, i]'),
                       ('opp_us','corrnp[side, side ^ 1, us]'),('opp_them','corrnp[side ^ 1, side ^ 1, them]'),
                       ('minor','corrnp[2, side, piece_key(st, 2)]'),('last','corrnp[3, side, max(0, p1)]')]:
        if w[name]:
            op='+' if w[name]>0 else '-'
            lines.append(f'    v {op}= np.int64({value}) * {abs(w[name])}')
    for name,pt in [('reply','p2'),('four','p4')]:
        lines += [f'    if p1 >= 0 and {pt} >= 0:',f'        v += np.int64(corrcont[{pt}, p1]) * {w[name]}']
    indent=lambda block: ''.join('    '+line for line in block.splitlines(True))
    s=(s[:start]+'    if CORR_FIT:\n'+indent('\n'.join(lines)+'\n')
       +'    else:\n'+indent(s[start:end])+s[end:])
    if w['minor']:
        s=replace(s,'    if CORR_MINOR_W:\n        j = piece_key', '    if CORR_FIT or CORR_MINOR_W:\n        j = piece_key')
    if w['last']:
        s=replace(s,'("corrnp", np.int16, (3, 2, CORR_SIZE)),','("corrnp", np.int16, (4, 2, CORR_SIZE)),')
        s=replace(s,'    if CORR_NP_W:\n        for c in range(2):','''    if CORR_FIT:
        j = max(0, p1)
        corrnp[3, side, j] += b - np.int64(corrnp[3, side, j]) * a // CORR_LIM
    if CORR_NP_W:
        for c in range(2):''')
    save(s)
    patch=difflib.unified_diff(original.splitlines(True),s.splitlines(True),'a/zsearch.py','b/zsearch.py')
    (HERE/'selected.patch').write_text(''.join(patch),encoding='utf8',newline='\n')

if __name__=='__main__':
    generate()
