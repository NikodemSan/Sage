from build import *
def freeze():
    sys.path.insert(0,str(Q))
    import window
    games=window.games()
    data={}
    for i,c in enumerate(read(Q/'cohort.json')['cases'][:11]):
        assert not c['control']
        game=games[c['archive']][c['round']]
        rows=[]
        for v in game['moves'][:len(c['prefix'])]:
            rows.append(dict(ply=v['ply'],request=v['request'],engine=v['engine'],response={k:v['response'][k] for k in ('depth','nodes','move','score_cp','tablebase') if k in v['response']}))
        data['g'+str(i)]=dict(case=c,game=dict(fen=game['fen'],moves=rows))
    for index in [10,61]:
        records=read(T/f'raw/cross-{index}.json')['rows']
        for policy in [0,4]:
            group,=[v for v in records if v['now']==policy==v['early'] and not v['forced']]
            for depth in ([18,19] if index==10 else [15,19]):
                key=f't{index}-{policy}-{depth}'
                data[key]=dict(case=read(T/'timed-cases.json')[index],policy=policy,depth=depth,ref=read(T/f'raw/grade-{index}.json')['scores'],
                    known=group['iterations'][:depth],prime=group['prime'])
    write(R/'cases.json',data)
    s=(Q/'history.py').read_text().replace('from window import chess','import chess')
    s=s.split('    baseline, depth, exact = matched')[0]+'''    assert all(x["exact"] for x in prime)
    return prime,lambda:matched(board,logged,watch)
'''
    (R/'prime.py').open('x',encoding='utf8',newline='').write(s)
    write(R/'plan.json',dict(hashes={k:sha(R/k) for k in ['build.json','build.py','prepare.py','prime.py','cases.json','probe.py']},
        sources={str(p.relative_to(Q.parent).as_posix()):sha(p) for p in [Q/'history.py',Q/'cohort.json',Q/'build.json',T/'timed-cases.json',T/'plan.json',*[T/f'raw/{a}-{i}.json' for a in ['cross','grade'] for i in (10,61)]]},
        state=read(Q/'build.json')['state'],cpus=[0,2,4,6,8,10],
        lanes=[['g5'],['g8','g3'],['g0','g10'],['g6'],['g9'],['g1','g2','g4','g7']],
        design='Diagnostics only. Replay the two TWIC roots from both policies. Generalise to all eleven prior archive errors. Require exact recorded primes and original moves, scores, depths and nodes. Use the final accepted aspiration call at completed depth. Track the first stage of each comparison plus its final stage where different. Restore the call state and replay identical prefix. Probe ordinary, depth only, wide PV only, both and wide with original cut role. Compare with alpha at entry. No engine patch or estimate of strength.'))
if __name__=='__main__':freeze()

