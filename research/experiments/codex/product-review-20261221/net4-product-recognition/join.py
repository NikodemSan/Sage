"""Audit the timing of recognition on the recovery sample. No new engine calls."""
from pathlib import Path
import json,csv,hashlib,chess
from collections import Counter
from statistics import median,mean
R=Path(__file__).resolve().parent
D=R.parent
A=D/'net4-product-decisions'
B=D/'net4-product-leverage'
C=D/'net4-product-paths'
def checked(p,h):
    v=p.read_bytes()
    assert hashlib.sha256(v).hexdigest()==h,p
    return json.loads(v) if p.suffix=='.json' else v.decode().splitlines()
def output(p,x):
    dest=R/p
    s=json.dumps(x,indent=1,sort_keys=True,allow_nan=False)+'\n'
    if dest.exists():assert dest.read_text()==s
    else:
        with dest.open('x',newline='\n') as f:f.write(s)
def clamp(x):
    return min(300,max(-300,x)) if x!=None else None
def data():
    g=checked(A/'games.json','e61fad8998196cba55513ae35c384c02998bc9b06ef84a1bb2890b6c48e3e59b')
    v=checked(A/'decisions.json','1916f0ba6bca356c9c375dcc4fa7c01bd6198c9781c6f6ea423eaacb90108c9e')
    m=checked(B/'evidence-sha256.json','df205e4348ea1074ea61f78841941158ab4015b9ba840375111fdacd932cfacd')
    known=checked(B/'reply.json',m['reply.json'])
    c=checked(C/'evidence-sha256.json','2ea6261aacc209a76191dc2bb51043335062f72c19e65f633fb83f1acdc544d7')
    path={(int(w['game']),int(w['ply'])):w for w in csv.DictReader(checked(C/'last-pass.tsv',c['last-pass.tsv']),delimiter='\t')}
    assert len(path)==124
    rows=[]
    for z in v:
        if 'second' not in z:continue
        step=z['decision']
        i=z['round'];p=step['ply']; ix=i,p
        game=g[i-1]; rec=path.get(ix,{})
        assert game['round']==i and game['arm']==step['arm']=='trial'
        seq={w['ply']:w for w in game['timeline']}
        assert seq[p]==step and z['score']==game['score']
        board=chess.Board(step['fen'])
        assert board.turn==z['colour'] and game['white' if board.turn else 'black']=='trial'
        teacher=z['second']; line=teacher['played']['pv']
        assert line[0]==step['move'] and teacher['alt']['pv'][0]==z['alt']
        for name in ['played','alt']:
            h=board.copy()
            for u in teacher[name]['pv']:h.push_uci(u)
        r=line[1] if len(line)>1 else None
        if rec:
            assert rec['played']==step['move'] and rec['alt']==z['alt'] and int(rec['pieces'])==step['pc']
            assert (rec['played_reply'] or None)==r and rec['fen']==step['fen']
        s0=clamp(step['score_cp'])
        def at(k):
            entry=seq.get(p+k)
            return entry.get('move') if entry else None
        same=0
        for u in line:
            if at(same)!=u:break
            same+=1
        actual=at(1)
        moves=[]
        for k in range(9):
            a=seq.get(p+k)
            if not a:break
            if k%2==0:assert chess.Board(a['fen']).fen()==board.fen()
            assert a['arm']==('control' if k%2 else 'trial')
            moves.append(a['move'])
            board.push_uci(a['move'])
        reply=rec.get('played_best')
        row=dict(game=i,ply=p,group=rec.get('group','other'),points=z['score'],pc=step['pc'],
            teacher=r,predicted=reply,stage=rec.get('played_seen'),actual=actual,
            expected=(r==reply) if rec and r else None,matched=r==actual and r is not None,
            actualLine=moves,teacherLine=line,common=same,firstDiff=('unknown' if same==len(line) or not at(same) else 'Product' if same%2==0 else 'opponent'),
            alt=z['alt'],s0=s0,fen=step['fen'],primary=z['primary'],control=z['control'],
            teacherPlayed=clamp(teacher['played']['cp']),teacherAlt=clamp(teacher['alt']['cp']),
            opening=game['opening'],depth=step['depth'],nodes=step['nodes'])
        for k in (1,2,4):
            nxt=seq.get(p+2*k,{})
            score=clamp(nxt.get('score_cp'))
            row['d'+str(k)]=score-s0 if score!=None and s0!=None else None
            if k==1:
                row.update(s1=score,nextNodes=nxt.get('nodes'),nextDepth=nxt.get('depth'))
        rows.append(row)
    assert len(rows)==683
    selected=[r for r in rows if r['group']!='other']
    assert Counter(r['group'] for r in selected)=={'control':60,'persistent':51,'recovered':13}
    for k in known['rows']:
        q,=[w for w in selected if w['game']==k['game'] and w['ply']==k['ply']]
        assert (q['predicted'],q['teacher'],q['actual'])==(k['sage'],k['teacher'],k['actual'])
    return rows
def subset(rows):
    per=[r for r in rows if r['group']=='persistent']
    broad=[r for r in per if r['pc']>=21 and r['points']<1]
    out={'crowded_nonwins':broad}
    hit=[r for r in broad if r['matched']]
    assert len(hit)==18 and sum(x['expected'] for x in hit)==10
    out['hit']=hit
    for label,vals in [('hit',hit),('crowded_nonwins',broad),('persistent',per),
        ('recovered',[r for r in rows if r['group']=='recovered']),('control',[r for r in rows if r['group']=='control']),
        ('all_flags',[r for r in rows if r['primary']]),('all_controls',[r for r in rows if r['control']]),
        ('crowded_controls',[r for r in rows if r['control'] and r['pc']>=21])]:
        out[label]=vals
        for key in [True,False]:
            chunk=[x for x in vals if x['matched']==key]
            out[label+('_match' if key else '_other')]=chunk
            for want in [True,False]:
                group=[x for x in chunk if x['expected']==want]
                if group:out[label+('_match' if key else '_other')+('_predicted' if want else '_unexpected')]=group
    return out
def stats(group):
    d={'n':len(group),'common3':sum(x['common']>=3 for x in group),'common4':sum(x['common']>=4 for x in group),
        'firstDiff':dict(Counter(x['firstDiff'] for x in group))}
    for k in ['d1','d2','d4','s0','teacherPlayed','teacherAlt']:
        v=[r[k] for r in group if r[k]!=None]
        d[k]=dict(n=len(v),median=median(v),mean=mean(v),drop20=sum(x<=-20 for x in v),drop40=sum(x<=-40 for x in v),rise20=sum(x>=20 for x in v),rise40=sum(x>=40 for x in v)) if v else None
    return d
if __name__=='__main__':
    assert __debug__
    rows=data(); splits=subset(rows)
    result={k:stats(v) for k,v in splits.items()}
    output('recognition.json',rows);output('summary.json',result)
    for label in ('hit','hit_match_predicted','hit_match_unexpected','persistent_match','persistent_other','recovered_match','control_match','all_flags_match','crowded_controls_match'):
        v=result[label]
        print(label,v['n'],v['d1'],v['d2']['median'],v['d4']['median'],v['common3'],v['common4'])
    for x in sorted(splits['hit'],key=lambda x:-x['expected']):
        print(*(x[k] for k in ['game','stage','pc','s0','teacherPlayed','teacherAlt','d1','d2','d4','common']))
