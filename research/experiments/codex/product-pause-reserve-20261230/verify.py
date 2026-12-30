"""Rebuild and verify fresh balanced panel without rerunning the grader."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from select_starts import *
import ast,statistics
def check():
    data=games()
    src={(issue,i):text for issue,i,text in data}
    seen=exclude()
    matches=set()
    results={}
    for tag,n,cap in [('confirmation',180,3)]:
        p=D/tag
        meta=J(p/'opening-audit.json')
        assert sha(p/'select_starts.py')==sha(D/'select_starts.py')
        assert set(meta['excluded'])==seen and len(seen)==10059
        assert meta['sf']==sha(SF) and meta['prior']==sha(PREV)
        assert meta['twic']==INPUTS and meta['seed']==SEED
        assert meta['threads']==1 and meta['hash_mib']==32 and meta['cpus']==[0,2,4,6,8,10]
        original=stream(data,seen.copy(),True)
        assert len(meta['audit']) % 60==0
        for r in meta['audit']:
            raw=next(original)
            assert all(raw[key]==r[key] for key in raw if key!='selected')

        lines=ast.literal_eval((p/'openings.py').read_text().split('=',1)[1].strip())
        assert len(lines)==n
        counts=Counter()
        accepted=[]
        for r in meta['audit']:
            eco=r['code']
            k=key(r['fen'])
            assert k not in seen
            seen.add(k)
            assert r['d16nodes']>0 and min(r['elo'])>=2250
            eligible=-35<=r['cp']<=35
            chosen=eligible and counts[eco]<cap and len(accepted)<n
            assert chosen==r['selected']
            if chosen:
                game_id=(r['issue'],r['game'])
                assert game_id not in matches
                matches.add(game_id)
                game=chess.pgn.read_game(io.StringIO(src[game_id]))
                b=chess.Board()
                label,san=lines[len(accepted)]
                assert label==f"{eco}-twic{r['issue']}-{r['game']}" and san==r['san']
                assert not game.errors and game.headers['ECO']==eco
                for text,m in zip(san.split(),islice(game.mainline_moves(),16),strict=True):
                    assert b.push_san(text)==m
                assert b.fen()==r['fen'] and b.is_valid() and b.ply()==16 and b.legal_moves.count()>=2 and not b.is_check() and not b.is_game_over(claim_draw=True)
                counts[eco]+=1
                accepted.append(r)
        assert len(accepted)==n and max(counts.values())<=cap
        results[tag]=dict(selected=len(accepted),audited=len(meta['audit']),excluded=len(meta['excluded']),
                codes=len(counts),mean_abs_cp=statistics.mean(abs(r['cp']) for r in accepted),
                signed_cp=statistics.mean(r['cp'] for r in accepted),
                maximum_multiplicity=max(counts.values()),by_issue=Counter(r['issue'] for r in accepted))
    assert len(matches)==180
    print(json.dumps(results,indent=2))
    with (D/'verified.json').open('x',encoding='utf8') as out:json.dump(results,out,indent=2)
    h={p.relative_to(D).as_posix():sha(p) for p in sorted(D.rglob('*')) if p.is_file() and p.suffix in ('.py','.md','.json','.zip')}
    with (D/'sha256.json').open('x',encoding='utf8') as out:json.dump(h,out,indent=2)
if __name__=='__main__':check()
