"""Sixteen nested regions. A square is oriented to the king's own colour."""
import io
import json

# zeval reads this restricted arithmetic expression from the weights metadata.
# The first two ranks have separate groups. Ranks three and four share groups.
# Farther ranks keep the original four regions.
EXPR='(1-rank//4)*(4*(rank-rank//3)+file//2)+(rank//4)*(8+2*(rank//2)+file//4)'
PARENT=(0,0,1,1,0,0,1,1,2,2,3,3,4,5,6,7)
ROWS=('00112233','44556677','8899aabb','8899aabb','ccccdddd','ccccdddd','eeeeffff','eeeeffff')
REFERENCE=tuple(int(c,16) for c in ''.join(ROWS))

def region(sq):
    r,f=divmod(sq,8)
    if r<2:
        return 4*r+f//2
    if r<4:
        return 8+f//2
    return 8+2*(r//2)+f//4

def loader(raw):
    before=b'self.w1.shape!=(6145,1024)'
    assert raw.count(before)==1
    result=raw.replace(before,b'self.w1.shape!=(12289,1024)')
    compile(result,'zengine.py','exec')
    return result

def clone(raw):
    import numpy as np
    data=io.BytesIO()
    with np.load(io.BytesIO(raw),allow_pickle=False) as src:
        a={k:src[k] for k in src.files}
    original=a['w1']
    assert original.shape==(6145,1024) and np.array_equal(original[-1],a['b1'])
    meta=json.loads(str(a['metadata']))
    c=meta['contract']
    assert c['king_buckets']==8 and c['inputs']==6144
    c.update(king_buckets=16,inputs=12288,name='sage-k16-cost-copy',king_region=EXPR)
    m={'contract':c,'purpose':'Identical function with duplicated T13 regions. Timing only.'}
    a['metadata']=np.array(json.dumps(m,sort_keys=True))
    a['w1']=np.concatenate([original[768*i:768*(i+1)] for i in PARENT]+[original[-1:]])
    for sq,b in enumerate(REFERENCE):
        rank,file=divmod(sq,8)
        assert b==region(sq)==eval(EXPR,{'__builtins__':{}},{'rank':rank,'file':file})
        old=2*(rank//2)+file//4
        assert PARENT[b]==old
        assert np.array_equal(a['w1'][b*768:b*768+768],original[old*768:old*768+768])
    np.savez(data,**a)
    return data.getvalue()
