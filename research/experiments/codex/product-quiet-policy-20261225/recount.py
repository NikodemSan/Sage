"""Recount the ranking with ordinary Python loops, including outcomes of tied scores."""
from menus import R, read, roots, features, source
from score import table, FILES, NAMES
from itertools import groupby
from collections import Counter
import sys


def verify(tag):
    assert __debug__ and tag in ('A','B')
    d = read(R/('fitcheck.json' if tag=='A' else 'heldout.json'))
    assert d['group']==tag and d['code']==source(FILES)
    w = table().tolist()
    for (slot,x),record in zip(roots(tag),d['roots'],strict=True):
        assert slot==record['slot']
        out = {k:Counter() for k in NAMES}
        score = [sum(w[i] for i in row) for row in features(x).tolist()]
        for _,stack in groupby(range(len(x)),key=lambda i:x[i,39]):
            ids = list(stack)
            v = x[ids[0]]
            if len(ids)<2 or not v[36] or any(x[i,28]<0 or x[i,30]<0 for i in ids):
                continue
            win = {i for i in ids if min(x[i,27],x[i,29])>v[7]}
            hidden = {i for i in win if x[i,31]==1}
            hard = bool(hidden) and v[35]<=v[7] and any(x[i,31]==2 for i in ids)
            cand = sorted(ids,key=lambda i:-score[i])
            first,second = ids[0] in win,cand[0] in win
            event = dict(menus=1,options=len(ids),possible=bool(win),hard=bool(hard),
                         changed=ids[0]!=cand[0],tied=score[cand[0]]==score[cand[1]],
                         old_first=first,new_first=second,retained=first and second,
                         lost=first and not second,gained=second and not first,
                         old_three=bool(win.intersection(ids[:3])),
                         new_three=bool(win.intersection(cand[:3])),
                         old_rescue=bool(hard and hidden.intersection(ids[:3])),
                         new_rescue=bool(hard and hidden.intersection(cand[:3])))
            out['all'].update(event)
            out['d3' if v[3]==3 else 'deeper'].update(event)
            if 21<=v[10]<=28:
                out['crowded'].update(event)
        for k in NAMES:
            assert out[k]==Counter(record[k]),(slot,k)
    print('recount verified',tag,len(d['roots']))


if __name__=='__main__':
    verify(sys.argv[1])
