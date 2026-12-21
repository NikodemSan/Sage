"""Independent move, generation, score and paired budget checks. Only complete iterations count."""
from pathlib import Path
from statistics import mean,median
from collections import Counter
import hashlib,json,csv,chess
R=Path(__file__).resolve().parent
D=R.parent
A=D/'net4-product-decisions'
P=D/'net4-product-paths'
Q=D/'net4-product-recognition'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def emit(fn,rows):
    p=R/fn
    if p.exists():assert read(p)==rows
    else:
        with p.open('x',newline='\n') as f:json.dump(rows,f,allow_nan=False,indent=1,sort_keys=True);f.write('\n')
def clip(v): return max(-300,min(v,300))
def position(b):return ' '.join(b.fen(en_passant='fen').split()[:4])
def revisit(b,u,searched):
    if u['score_cp']<150 or u['depth']<6 or b.halfmove_clock<4:return False
    def old(move):
        b.push_uci(move)
        half=b.halfmove_clock
        seen=half and position(b) in searched[-half:]
        b.pop()
        return seen
    return bool(old(u['move']) and any(not old(m.uci()) for m in list(b.legal_moves)))
def records():
    idx=read(R/'verified.json')
    assert idx['count']==len(idx['files'])==124 and sha(R/'lock.json')==idx['lock']
    lock=read(R/'lock.json')
    assert all(sha(R/k)==h for k,h in lock['scripts'].items())
    assert sha(A/'decisions.json')==lock['teacher']=='1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e'
    assert sha(A/'games.json')=='e61fad8998196cba55513ae35c384c02998bc9b06ef84a1bb2890b6c48e3e59b'
    assert sha(Q/'recognition.json')==lock['parent']
    assert sha(P/'matched.json')==lock['frozen']
    orig=read(P/'matched.json')['files']
    games=read(A/'games.json')
    recognition={(x['game'],x['ply']):x for x in read(Q/'recognition.json') if x['group']!='other'}
    source={(x['round'],x['decision']['ply']):x for x in read(A/'decisions.json') if 'second' in x}
    triple={(x['round'],x['ply']):x for x in read(A/'extended.json')['prices']}
    out=[];spent=nodes=0
    for key,digest in idx['files'].items():
        path=R/'raw'/key
        assert sha(path)==digest
        z=read(path)
        assert z['lock']==idx['lock'] and z['matched'] and key==z['name']+'.json'
        assert z['name'] in lock['jobs'][str(z['cpu'])]
        i,p=ix=tuple(map(int,z['name'].split('-')))
        base=source[ix]; q=recognition[ix]; price=base['second']
        f=P/'raw'/('%03d.json'%i)
        assert sha(f)==orig[f.name]
        prior=read(f)['traces'][z['name']]
        root=z['control']
        assert root==prior['decision'] and prior['state']['sha']==z['state']
        assert q['group']==z['group']
        t=base['decision'];vals=triple[ix]
        assert root['observed']==vals['old']=={k:t[k] for k in ('nodes','score_cp','depth','move')}
        assert root['observed']==root['sequence'][-1]
        n=t['nodes'];nodes+=n
        game=games[i-1]
        b=chess.Board(game['fen'])
        seen=[]
        for a in game['timeline']:
            seen.append(position(b))
            if a['ply']==p:break
            b.push_uci(a['move'])
        assert a==t and b.fen()==chess.Board(q['fen']).fen()
        if game['timeline'][0]['arm']=='control':seen=seen[1:] # history starts at first Product call
        assert len(seen)==z['hist'],(i,p,len(seen),z['hist'])
        arms={}
        for name,move in [('played',t['move']),('alt',base['alt'])]:
            o=z['arms'][name]
            c=b.copy();c.push_uci(move)
            assert c.fen()==o['fen'] and move==o['move']
            assert o['count']==c.legal_moves.count()
            assert 0<=o['nodes']<=o['cap']==n//256*256
            spent+=o['nodes']
            if o['nodes']:assert o['generation']==(root['generation']+1)%256
            else:assert not o['cap'] or o['count']<2
            prev=0
            for j,w in enumerate(o['seq'],1):
                assert w['depth']==j and prev<w['nodes']<=o['nodes']
                assert c.parse_uci(w['move'])
                prev=w['nodes']
            arms[name]=(c,o)
        assert price['delta2k']==price['alt']['expect2k']-price['played']['expect2k']
        assert price['cp']==clip(price['alt']['cp'])-clip(price['played']['cp'])
        for k,cap in [('short',n//20),('long',n)]:
            row=dict(key=z['name'],budget=k,group=z['group'],pc=q['pc'],n=n,root=t['score_cp'],match=q['matched'],
                predicted=q['expected'],points=q['points'],hit=q['pc']>=21 and q['points']<1 and q['matched'],
                dd=q['d1'],triple=vals['new']['move'],original=t['move'],challenger=base['alt'],
                priceCp=price['cp'],price2k=price['delta2k'],swing=0,wdl2k=0,switch=False,margin=None,drop=None,lift=None)
            for name,(c,o) in arms.items():
                seq=[a for a in o['seq'] if a['nodes']<=cap]
                teacher=price[name]['pv']
                if seq:
                    w=seq[-1]
                    row[name]=dict(depth=w['depth'],nodes=w['nodes'],score=-w['score_cp'],reply=w['move'],
                        same=len(teacher)>=2 and w['move']==teacher[1],revisit=revisit(c,w,seen))
                else:row[name]=None
            if row['played'] and row['alt']:
                x,y=row['played']['score'],row['alt']['score']
                row.update(margin=y-x,drop=clip(t['score_cp'])-clip(x),lift=clip(y)-clip(t['score_cp']),
                    switch=y>x,swing=price['cp'] if y>x else 0,wdl2k=price['delta2k'] if y>x else 0)
            out.append(row)
    assert len(out)==248 and spent<=2*nodes
    return out,nodes,spent
def summarize(v):
    x=[r for r in v if r['margin']!=None];s=[r for r in v if r['switch']]
    def med(key,a=x):return median([r[key] for r in a]) if a else None
    def split(a):return dict(Counter(('both' if w['drop']>=20 and w['lift']>=20 else 'drop' if w['drop']>=20 else 'lift' if w['lift']>=20 else 'neither') for w in a))
    return dict(n=len(v),paired=len(x),switched=len(s),crowded=sum(z['pc']>=21 for z in s),
        strong=sum(z['margin']>=20 for z in s),meanCp=mean(z['swing'] for z in v),total2k=sum(z['wdl2k'] for z in v),
        reversals=sum(z['wdl2k']<=-160 and z['swing']<=-20 for z in s),
        gains=sum(z['wdl2k']>=160 and z['swing']>=20 for z in s),
        rescuePotential=sum(any(w[m] and w[m]['revisit'] for m in ('played','alt')) for w in v),
        medMargin=med('margin'),medDrop=med('drop'),medLift=med('lift'),components=split(x),selected=split(s),
        selectedDrop=med('drop',s),selectedLift=med('lift',s),playedReply=sum(z['played']['same'] for z in x),
        altReply=sum(z['alt']['same'] for z in x),neg20=sum(z['margin']<=-20 for z in x))
def main():
    rows,nodes,spent=records()
    result=dict(originalNodes=nodes,extraNodes=spent,lock=sha(R/'lock.json'))
    for k in ['short','long']:
        r=[z for z in rows if z['budget']==k]
        d=result[k]={}
        for name in ('persistent','control','recovered'):
            part=[z for z in r if z['group']==name]
            d[name]=summarize(part)
            if name=='persistent':
                d['hit']=summarize([z for z in part if z['hit']])
                d['crowded']=summarize([z for z in part if z['pc']>=21])
            print(k,name,d[name])
    pc=result['short']['persistent'];ct=result['short']['control']
    result['shortGate']=pc['switched']>=6 and pc['crowded']>=3 and ct['reversals']<2 and ct['total2k']>0
    result['longSignal']=result['long']['persistent']['strong']>=10
    emit('comparisons.json',rows);emit('result.json',result)
    print('gates',result['shortGate'],result['longSignal'],nodes,spent)
if __name__=='__main__':
    assert __debug__;main()
