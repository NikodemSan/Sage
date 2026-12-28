"""Condense exposure and thresholds for the report. Do not pool strength estimates."""
import sys,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from statistics import median
from inventory import HERE, table, REF, PRIMARY, PREFIX, git
from trace import read, by_clock, PHASES

def total(rows,k):
    return sum(float(r[k]) for r in rows)

def main():
    old=list(csv.DictReader(git('show',REF[PRIMARY]+':'+PREFIX+'strategy-20261221/matches.tsv').decode().splitlines(),delimiter='\t'))
    new=list(read('matches.tsv'))
    assert len(old)==23 and old==new[:23]
    for r in read('overlap.tsv'):
        if r['trial'] in ('product-fresh','dense-long','packed-long'):
            assert all(int(v)==0 for k,v in r.items() if k not in ('trial',r['trial']))
    report=[]
    turn=list(read('turn.tsv'))
    for time in ('long','fast'):
        def sub(name):return [r for r in read(name+'.tsv') if by_clock(r['trial'])==time]
        e=sub('exposure')
        t=sub('surprises')
        ends=sub('endings')
        g=sub('roots')
        nd=sum(r['t13_result']!='0' for r in g)
        w=sum(r['t13_result']=='1' for r in g)
        print(time,len(g),w,nd-w,'draws',len(g)-nd,'exposure',int(total(e,'searches')),round(total(e,'seconds')),'sec')
        q=[r for r in ends if r['group']=='threefold_repetition']
        print('repetitions',*[int(total(q,k)) for k in ('games','short','still_opening','many_pieces','edge_recent','edge_anytime','edge_pawn')])
        def part(arr,key):
            return [r for r in arr if key=='any' or r['group']==key]
        for phase in PHASES+['any']:
            a,b=part(e,phase),part(t,phase)
            if not a or not b:continue
            n=total(b,'at_risk')
            report.append((time,phase,
                int(total(a,'searches')),round(100*total(a,'seconds')/total(e,'seconds'),2),
                round(100*total(a,'close_s')/total(e,'seconds'),2),
                round(100*total(a,'settled_s')/total(e,'seconds'),2),
                int(n),round(total(b,'depth')/n,2),
                *[int(total(b,k)) for k in ('drop30','drop50','drop100','gain50','drop50_loss')],
                round(1000*total(b,'drop50')/n,2)))
        for margin in ('50','100','150'):
            for side in ('L','W'):
                v=[r for r in turn if r['clock']==time and r['side']==side and r['margin']==margin]
                print(time,margin,side,len(v),'by phase',*[sum(r['phase']==j for r in v) for j in PHASES],
                       'median ply',median(int(r['ply']) for r in v),'s',median(float(r['seconds']) for r in v),
                      'initial',int(total(v,'at_start')),'over half',sum(float(r['seconds'])>=(60 if time=='long' else 5) for r in v))
    table('risk.tsv','clock phase searches time_pct close_pct over2_pct two_ply mean_d drop30 drop50 drop100 gain50 drop50_lost drop50_per1000'.split(),report)
    q=list(read('repeats.tsv'))
    print('starts',len(q),'unique',sum(r['responses']=='1' for r in q),'disagree',total(q,'disagreements')/total(q,'comparisons'))
    print('all games',int(total(new,'games')),'120+0.5',int(total([r for r in new if r['clock']=='120+0.5'],'games')),
          'PGNs',int(total(list(read('archives.tsv')),'records')))
    print('all unique bytes',int(total(list(read('evidence.tsv')),'bytes')))

if __name__=='__main__':
    assert __debug__
    main()
