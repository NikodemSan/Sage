"""Claude's historical studies are separate from the desktop game counts."""
from collections import Counter
import csv
import io

from inventory import PRIMARY, REF, git, table, save


def read(p):
    return list(csv.DictReader(io.StringIO(git('show',REF[PRIMARY]+':'+p).decode('utf-8-sig'))))


def key(r):
    return (r['tag'],int(r['idx']))


def main():
    results=read('research/experiments/claude/raw/match-results.csv')
    counts=Counter()
    for r in results:
        if not r['games']:
            assert not any(r[k] for k in ('wins','draws','losses'))
            continue
        assert int(r['games'])==sum(int(r[k]) for k in ('wins','draws','losses'))
        counts[r['where']]+=int(r['games'])
    src=read('analysis/games_summary.csv')
    mis=read('analysis/mistakes.csv')
    cases=[r for r in mis if r['kind'] in ('decisive','biggest_drop_no_single_decisive')]
    assert len(src)==len(set(map(key,src)))==1502
    assert len(mis)==2570 and len(cases)==len(set(map(key,cases)))==682
    assert set(map(key,cases))==set(key(r) for r in src if r['sage_score']=='0')
    rec=read('analysis/sage_replay_scores.csv')
    match={}
    for mode in ('normal','long'):
        a=[r for r in rec if r['mode']==mode]
        assert len(a)==len(cases) and set(map(key,a))==set(map(key,cases))
        match[mode]={key(r):r for r in a}
    phase_type=Counter((r['phase'],r['type']) for r in cases)
    report=read('analysis/decisive_phase_type_counts.csv')
    assert phase_type=={(r['phase'],r['type']):int(r['count']) for r in report}
    rows=[]
    for tag in sorted({r['tag'] for r in src})+['all']:
        group=[g for g in src if tag in ('all',g['tag'])]
        lost=[r for r in cases if tag in ('all',r['tag'])]
        same=[]
        for mode in match:
            items=[match[mode][key(r)] for r in lost]
            assert all(item['fen']==r['fen'] and item['played']==r['uci'] for r,item in zip(lost,items))
            same.append(sum(item['played']==item['sage_move'] for item in items))
        pcs=[sum(p.isalpha() for p in r['fen'].split()[0]) for r in lost]
        wdl=[sum(g['sage_score']==k for g in group) for k in ('1','0.5','0')]
        rows.append([tag,len(group),*wdl,*[sum(lo<=n<=hi for n in pcs) for lo,hi in
                     [(1,8),(9,20),(21,28),(29,32)]],*same])
    table('legacy.tsv',('net','analysed','W','D','L','loss_1to8','loss_9to20','loss_21to28','loss_29to32',
                        'same_as_played_normal','same_as_played_long'),rows)
    save('legacy.json',dict(matched_summary_rows=len(results),rows_without_counts=[r['step'] for r in results if not r['games']],
         games_listed_by_host=counts,game_summaries=len(src),mistake_rows=len(mis),decisive_with_fallback=len(cases),
         replay=Counter(r['mode'] for r in rec),phase=Counter(r['phase'] for r in cases),
         kind=Counter(r['type'] for r in cases)))


if __name__=='__main__':
    assert __debug__
    main()
