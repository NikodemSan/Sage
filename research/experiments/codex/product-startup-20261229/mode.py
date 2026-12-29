"""Two independent compilation choices. All calls on the playing path stay eager."""
import re
EXTRA={'zboard.py':['in_check'],'zsearch.py':['pawn_key','legal_checking_move'],'zeval.py':['evaluate']}
def tune(name,source,tag):
    assert tag in ('lean','views','both')
    lean=tag in ('lean','both')
    views=tag in ('views','both')
    if not lean and name!='zboard.py':return source
    s=source.decode('utf-8-sig').replace('\r\n','\n')
    assert '\r' not in s
    if lean:
        for helper in EXTRA[name]:
            pat=r'(?m)^@fixed\([^\n]+\)\n(?=def '+helper+r'\()'
            s,n=re.subn(pat,'@njit(cache=False, nogil=True, error_model="numpy")\n',s)
            assert n==1,helper
    if name=='zboard.py':
        point='    def deco(fn):\n'
        assert s.count(point)==1
        code=''
        if lean:
            code+='''        # The engine only needs Python and nopython entry points.
        kw["no_cfunc_wrapper"] = True
'''
        if views:
            code+='''        # Arrays are caller-owned. Keep NRT at the Python clock boundary.
        if fn.__name__ != "check_time":
            kw["_nrt"] = False
'''
        s=s.replace(point,point+code)
    compile(s,name,'exec')
    return s.encode('utf-8')
