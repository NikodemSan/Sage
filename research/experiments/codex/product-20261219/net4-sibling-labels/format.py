"""Technical pilot limited to one complete, checked Lichess evaluation frame. No Sage outputs."""
from prefix import *
import collections,io
import chess,zstandard as z
from collections import Counter
def frame(prefix):
    data=prefix.read_bytes()
    assert read(R/'sample.json')['sha256']==sha(data)
    assert data[:8]==bytes.fromhex('502a4d1804000000')
    n=int.from_bytes(data[8:12],'little')
    assert data[n+12:n+20]==data[:8]
    assert z.get_frame_parameters(data[12:]).has_checksum
    chunk=z.ZstdDecompressor().decompress(data[12:n+12],max_output_size=256*1024**2,allow_extra_data=False)
    return chunk,dict(bytes=n,source=sha(data[12:n+12]),plain=sha(chunk),length=len(chunk))
def sorted_candidate(rec,c):
    """One pair per position, White centipawns in the archive, larger better for white."""
    c['complete']+=1
    side=rec['fen'].split()[1]
    sign=1 if side=='w' else -1
    many=[e for e in rec['evals'] if len(e['pvs'])>=2]
    if not many:return
    c['multiple']+=1
    e=max(many,key=lambda e:(e['depth'],e['knodes'],len(e['pvs'])))
    a,b=e['pvs'][:2]
    if 'cp' not in a or 'cp' not in b:return
    delta=sign*(a['cp']-b['cp'])
    c['orientation_'+side+('_sorted' if delta>0 else '_reversed' if delta<0 else '_equal')]+=1
    if e['depth']<18 or e['knodes']<100:return
    c['depth18_100k']+=1
    if abs(a['cp'])>300 or abs(b['cp'])>300 or not 10<=delta<=180:return
    c['competitive']+=1
    return e
def extract(rec,e,c):
    b=chess.Board(rec['fen']+' 0 1')
    if not b.is_valid() or b.is_check():return
    c['valid_quiet_root']+=1
    pair=[]
    for p in e['pvs'][:2]:
        q=b.copy(stack=False)
        u=p['line'].split()
        if len(u)<2:return
        m=q.parse_uci(u[0])
        if not m or m.promotion or q.is_capture(m):return
        q.push(m)
        if q.is_check():return
        assert q.is_valid() and q.turn!=b.turn
        nxt=q.parse_uci(u[1])
        if not nxt or nxt.promotion or q.is_capture(nxt):return
        pair.append((q.fen(),p['cp'] if q.turn else -p['cp'],m.uci(),nxt.uci()))
    assert pair[0][0]!=pair[1][0] and pair[0][1]+10<=pair[1][1]
    c['pair']+=1
    c['child_'+('black' if b.turn else 'white')]+=1
    if b.occupied.bit_count()>=21:c['crowded']+=1
    return pair
def run():
    chunk,info=frame(dest)
    c=Counter()
    output=[]
    for line in chunk.split(b'\n')[:-1]:
        rec=json.loads(line)
        e=sorted_candidate(rec,c)
        if e is None:continue
        try:pair=extract(rec,e,c)
        except (ValueError,AssertionError):c['invalid']+=1;continue
        if pair:output.append([rec['fen'],pair,e['depth'],e['knodes']])
    print(info,dict(c))
    save(R/'examples.json',output[:16])
    save(R/'format.json',dict(frame=info,counts=dict(c),chess=chess.__version__,zstd=z.__version__,script=sha(Path(__file__).read_bytes())))
if __name__=='__main__':run()
