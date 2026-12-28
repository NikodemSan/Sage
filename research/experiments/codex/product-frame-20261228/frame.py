"""Rebuild zengine, zsearch and zeval with one owner for fixed search storage."""
import re
DTYPE='''# Work varies by engine, not by recursive call. Pass a single owner and
# take short-lived typed views. Neural parameters can have different shapes.
from numba import from_dtype
from zboard import HIST, MAX_PLY

WORK_DTYPE = np.dtype([
    ("bd", np.int8, (120,)),
    ("st", np.int32, (16,)),
    ("undo", np.int32, (MAX_PLY + 2, 9)),
    ("hs", np.int64, (HIST,)),
    ("sinfo", np.int64, (SI_SIZE,)),
    ("tinfo", np.float64, (2,)),
    ("ss", np.int64, (SS_ROWS, 4)),
    ("sbuf", np.int32, (128,)),
    ("mvbuf", np.int32, (MAX_PLY + 2, 256)),
    ("scbuf", np.int32, (MAX_PLY + 2, 256)),
    ("killers", np.int32, (MAX_PLY + 2, 2)),
    ("history", np.int32, (2, 120 * 120)),
    ("counter", np.int32, (PT_SIZE,)),
    ("caphist", np.int32, (PT_SIZE, 13)),
    ("cont", np.int16, (PT_SIZE, PT_SIZE)),
    ("corr", np.int32, (2, CORR_SIZE)),
    ("tt", np.int64, (2 * TT_SIZE,)),
], align=True)
WORK = from_dtype(WORK_DTYPE)


'''

FIELDS='bd st undo hs sinfo tinfo ss sbuf mvbuf scbuf killers history counter caphist cont corr tt'.split()

BIND='''def _board_field(name):
    # Replacing a board array must update the original storage seen by Numba.
    def get(engine):
        return engine._storage[name]

    def set_field(engine, value):
        engine._storage[name][:] = value

    return property(get, set_field)


class Engine:
    bd = _board_field("bd")
    st = _board_field("st")
    undo = _board_field("undo")
    hs = _board_field("hs")

'''

def change(s,old,new,count=1):
    assert s.count(old)==count,(old,s.count(old))
    return s.replace(old,new)

def engine(s):
    s=change(s,'class Engine:\n',BIND)
    a=s.index('        self.bd, self.st, self.undo, self.hs = zb.new_state()')
    b=s.index('        self.tbl_mg = ze.TBL_MG.copy()',a)
    init='''        assert 1 << tt_bits == zs.TT_SIZE, "TT size is compiled into the search"
        self._work = np.zeros(1, dtype=zs.WORK_DTYPE)
        self._storage = self._work[0]
        self.bd, self.st, self.undo, self.hs = zb.new_state()
        self.contempt = 0
'''
    init+=''.join(f'        self.{k} = self._storage["{k}"]\n' for k in FIELDS[4:])
    s=s[:a]+init+s[b:]
    a=s.index('score = zs.negamax(')
    b=s.index('\n',s.index('self.b2, True, False)',a))
    return s[:a]+'''score = zs.negamax(self._work, depth, alpha, beta, self.mode,
                                   self.acc, self.w1, self.w2, True, False)'''+s[b:]

def evaluator(s,w):
    a=s.index('def evaluate(bd,st,mode,tbl_mg,tbl_eg,acc,ply,w1,w2,b2):')
    start=s.rindex('@fixed(',0,a)
    end=s.index('\n',a)+1
    # Keep the old external signature. Internal callers pass only live arguments.
    wrapper=s[start:end]+'    return evaluate_net(bd, st, acc, ply, w1, w2)\n'
    return s[:start]+f'''@fixed((int8[::1], int32[::1], int32[:, :, ::1], int64, int16[:, ::1], {w}[::1]))
def evaluate_net(bd, st, acc, ply, w1, w2):
'''+s[end:].rstrip()+'\n\n\n'+wrapper

def signature(s,name,w):
    q=(name=='qsearch')
    a=s.index('def '+name+'(')
    start=s.rindex('@fixed(',0,a)
    end=s.index('\n',s.index('):',a))+1
    names='work, '+('' if q else 'depth, ')+'alpha, beta, mode, acc, w1, w2'+('' if q else ', can_null, cut_node')
    sig='WORK[::1], '+('' if q else 'int64, ')+'int64, int64, int64, int32[:, :, ::1], int16[:, ::1], '+w+'[::1]'+('' if q else ', boolean, boolean')
    code=('@fixed(int64('+sig+'))\ndef '+name+'('+names+'):\n    state = work[0]\n')
    fields='bd st undo hs sinfo tinfo sbuf mvbuf scbuf caphist corr tt'.split() if q else FIELDS
    code+=''.join(f'    {k} = state["{k}"][:]\n' for k in fields)
    return s[:start]+('' if not q else DTYPE)+code+s[end:]

def search(s,w):
    s=change(s,'from zeval import evaluate, nn_push','from zeval import evaluate_net, nn_push')
    s=change(s,'evaluate(bd, st, mode, tbl_mg, tbl_eg, acc, ply, w1, w2, b2)',
             'evaluate_net(bd, st, acc, ply, w1, w2)',4)
    for name in ['qsearch','negamax']:
        s=signature(s,name,w)
        def call(m):
            parts=[p.strip() for p in m[1].split(',')]
            assert parts[:6]==['bd','st','undo','hs','mvbuf','scbuf']
            assert parts[parts.index('mode'):parts.index('b2')+1]==['mode','tbl_mg','tbl_eg','acc','w1','w2','b2']
            names=['work']+parts[6:parts.index('sinfo')]+['mode','acc','w1','w2']+parts[parts.index('b2')+1:]
            return name+'('+', '.join(names)+')'
        s,n=re.subn(name+r'\((bd, st, undo, hs, [^()]+)\)',call,s)
        assert n==2,(name,n)
    assert 'tbl_mg' not in s
    return s

def transform(name,data,packed=False):
    if name not in ('zsearch.py','zengine.py','zeval.py'):return data
    s=data.decode().replace('\r\n','\n')
    w='int16' if packed else 'float64'
    if name=='zengine.py':s=engine(s)
    elif name=='zsearch.py':s=search(s,w)
    else:s=evaluator(s,w)
    compile(s,name,'exec')
    return s.encode()
