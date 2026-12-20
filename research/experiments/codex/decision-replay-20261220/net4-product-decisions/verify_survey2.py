"""Independent checks of chronological records, Stockfish PVs, votes and selection."""
import gzip, hashlib, json, sys, time
from collections import Counter
import chess
from inventory import R,CPUS,read,sha,store,validate
RAW=R/'raw'
def audit_line(board,v,force,budget,stats):
    rows=v['trace'];high=v['max_nodes']
    assert rows and (high>=budget or rows[-1]['mate'] is not None or rows[-1]['depth']==245)
    prev=0
    replay=board.copy(stack=False);moves=[]
    for row in rows:
        assert prev<=row['nodes']<=high and row['depth']>0
        prev=row['nodes']; pv=row['pv']
        assert pv and len(pv)<=10 and (not force or pv[0]==force)
        assert len(row['wdl'])==3 and min(row['wdl'])>=0 and sum(row['wdl'])==1000
        same=0
        while same<min(len(moves),len(pv)) and pv[same]==moves[same]:same+=1
        for n in range(same,len(moves)):replay.pop()
        for u in pv[same:]:
            assert u!='0000'
            replay.push_uci(u)
        moves=pv
    last=rows[-1]
    stats['lines']+=len(rows);stats['queries']+=1;stats['nodes']+=high
    if high<budget:
        b=board.copy(); b.push_uci(last['pv'][0])
        if last['mate'] is not None:why='mate'
        elif b.is_repetition(3):why='third'
        elif b.is_insufficient_material():why='insufficient'
        elif b.is_fifty_moves():why='fifty'
        elif b.is_stalemate():why='stalemate'
        elif b.legal_moves.count()==1:
            b.push(next(iter(b.legal_moves)))
            assert b.is_repetition(3)
            why='third_only_reply'
        elif len(last['pv'])>=2:
            b.push_uci(last['pv'][1])
            assert b.is_fifty_moves()
            why='fifty_in_pv'
        else:raise AssertionError('unexplained short search')
        if why!='mate':
            assert last['depth']==245 and last['cp']==0
            gap=abs(last['wdl'][0]-last['wdl'][2])
            assert gap<=1
            stats['draw_wdl_one_unit']+=gap
        stats['short_'+why]+=1
    return last
def grade(board,item,budget,stats):
    a,p=item['alt'],item['played']
    assert a!=p and sorted(item['values'])==sorted((a,p))
    grades={}
    for u in (a,p):
        v=audit_line(board,item['values'][u],u,budget,stats)
        grades[u]=dict(cp=v['cp'],mate=v['mate'],depth=v['depth'],expect2k=1000+v['wdl'][0]-v['wdl'][2],pv=v['pv'])
    w=grades[a]['expect2k']-grades[p]['expect2k']
    cp=lambda u:max(-300,min(300,grades[u]['cp']))
    c=cp(a)-cp(p)
    assert item['gap']==dict(cp=c,delta2k=w)
    return dict(cp=c,delta2k=w,alt=grades[a],played=grades[p],flag=(w>=160 or c>=40),strong=w>=160 and c>=20)
def fetch(mode,n,cpu,files,lock,selection):
    p=RAW/mode/f'{n:03}.json.gz'
    assert sha(p)==files[mode][str(n)]
    with gzip.open(p,'rb') as f:r=json.load(f)
    assert r['round']==n and r['mode']==mode and r['cpu']==cpu and r['lock']==lock and r['selection']==selection
    assert len(set(t['ply'] for t in r['rows']))==len(r['rows'])
    return {t['ply']:t for t in r['rows']}
def checked():
    import survey2
    games=validate()
    assert survey2.ck()==read(R/'lock2.json')
    assert sha(R/'lock.json')==read(R/'correction.json')['old']
    for f,h in read(R/'collected.json').items():assert sha(R/f)==h
    correction=read(R/'correction.json')
    for k,h in correction['errors'].items():assert sha(RAW/k)==h
    files={m:read(R/(m+'-files.json')) for m in ('scan','deep')}
    assert all(files['scan'][k]==h for k,h in correction['kept'].items())
    selected=read(R/'selected.json');digest=sha(R/'selected.json');lock=sha(R/'lock2.json')
    stats=Counter()
    answers=[]
    for ix,g in enumerate(games):
        n=g['round'];cpu=CPUS[ix%6]
        assert n==ix+1
        first=fetch('scan',n,cpu,files,correction['old'] if str(n) in correction['kept'] else lock,None)
        second=fetch('deep',n,cpu,files,lock,digest)
        board=chess.Board(g['fen'])
        expected=[];rest=[]
        for d in g['timeline']:
            assert d['ply']==board.ply()
            if d['arm']=='trial' and d['eligible']:
                k=d['ply']
                assert board.fen()==d['fen'] and board.legal_moves.count()>=2 and not d['tablebase']
                x=first.pop(k)
                t=audit_line(board,x['nomination'],None,160000,stats)
                a=x['alt'];p=x['played']
                assert a==t['pv'][0] and d['move']==p
                v=dict(round=n,source=g['source_run'],opening=g['opening'],score=g['score'],
                        termination=g['termination'],colour=g['white']=='trial',decision=d,
                        alt=a,nom_depth=t['depth'],nom_cp=t['cp'],agreement=a==p,selected=False,
                        primary=False,flag=False,control=False)
                if a!=p:
                    result=grade(board,x,320000,stats)
                    (expected if result['flag'] else rest).append(k)
                    v.update(first=result,flag=result['flag'])
                    if k in second:
                        y=second.pop(k)
                        assert y['played']==p and y['alt']==a and y['control']==(not result['flag'])
                        r=grade(board,y,3000000,stats)
                        v.update(second=r,selected=True,control=y['control'],primary=result['strong'] and r['strong'])
                else:assert 'values' not in x and 'gap' not in x
                assert v['selected']==(v['flag'] or k==selected[str(n)]['control'])
                answers.append(v)
            board.push_uci(d['move'])
        control=min(rest,key=lambda k:hashlib.sha256(f'sage1912:{n}:{k}'.encode()).digest()) if rest else None
        assert selected[str(n)]==dict(flagged=expected,control=control,unflagged=len(rest))
        assert not first and not second
        if n%60==0:print(n,len(answers),stats,flush=True)
    assert len(answers)==20648
    assert stats['queries']==len(answers)+2*sum(not v['agreement'] for v in answers)+2*sum(v['selected'] for v in answers)
    store(R/'decisions.json',answers)
    store(R/'verified.json',dict(stats=stats,rows=len(answers),sha=sha(R/'decisions.json'),
                                script=sha(R/'verify_survey2.py'),prior=sha(R/'verify_survey.py'),short=sha(R/'short-audit.json'),collected=sha(R/'collected.json')))
    print('Verified',sha(R/'verified.json'),flush=True)
if __name__=='__main__':
    assert __debug__
    checked()
