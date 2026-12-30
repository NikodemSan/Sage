"""Price the three otherwise unobserved choices at the first extra depth."""
import json,sys,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from first import raw,read
from inputs import archive,sha,save,JUDGE
from replay import query,pin,DEEP
from report import metric
import chess,chess.engine

def run(executable):
    assert __debug__
    files,timelines=archive()
    assert files==read('lock.json')['source']
    jobs=read('targets.json')['jobs']
    target=D/'extra.json'
    result={}
    if executable:
        assert sha(executable)==JUDGE and not target.exists()
        pin(2)
        eng=chess.engine.SimpleEngine.popen_uci(str(executable),creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        assert 'Stockfish 18' in eng.id['name']
        eng.configure({'Threads':1,'Hash':32,'UCI_ShowWDL':True})
    else:
        result=read('extra.json')
        assert result['sf']==JUDGE and result['budget']==DEEP and result['first']==sha(D/'first.json')
        result=result['grades']
    outside=0
    deltas=[]
    try:
        for job in jobs:
            name=job['id']
            todo={p['ply']:p for p in job['points'] if 'funded' in p['roles']}
            if not todo:continue
            logs={r['ply']:r for r in raw(name,'replay')['prefix']}
            grades=raw(name,'grade')['trace']
            turns=timelines[name]
            b=chess.Board(turns[0]['fen'])
            for d in turns:
                if not todo:break
                k=d['ply']
                assert d['fen']==b.fen()
                if k in todo:
                    info=todo.pop(k)
                    r=logs[k]
                    assert r['same'] and r['boost']
                    q=r['alternatives'][str(info['cap'])]
                    depth=d['depth']
                    u=q['seq'][depth][0] if len(q['seq'])>depth else q['result']['move']
                    assert info['move']==d['move']
                    if u!=d['move']:
                        if u!=q['result']['move']:
                            outside+=1
                            key=name+'/'+str(k)
                            if executable:
                                result[key]={v:query(eng,b,DEEP,v) for v in sorted([d['move'],u])}
                            pair=result[key]
                            assert set(pair)=={u,d['move']}
                        else:pair=grades[str(k)]
                        x,s=metric(pair,u)
                        y,t=metric(pair,d['move'])
                        deltas.append(dict(game=name,ply=k,old=d['move'],move=u,cp=s-t,gain=x-y))
                b.push_uci(d['move'])
            assert not todo
    finally:
        if executable:eng.quit()
    checks=read('first.json')['counts']['funded']
    assert outside==checks['other_choice']==len(result)==3 and len(deltas)==checks['first_changes']==16
    out=dict(sf=JUDGE,budget=DEEP,first=sha(D/'first.json'),grades=result,deltas=deltas,
             gain=sum(r['gain'] for r in deltas)/2000,cp=sum(r['cp'] for r in deltas))
    save(target,out)
    print(len(deltas),out['gain'],out['cp'],[r for r in deltas if r['game']+'/'+str(r['ply']) in result])
if __name__=='__main__':run(Path(sys.argv[1]) if sys.argv[1:] else None)
