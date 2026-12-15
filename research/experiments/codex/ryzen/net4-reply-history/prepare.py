from make import *
sys.path.insert(0,str(Q))
import window
tables=window.games()
cases={}
for i,c in enumerate(read(Q/'cohort.json')['cases']):
    g=tables[c['archive']][c['round']]
    moves=[dict(ply=v['ply'],request=v['request'],engine=v['engine'],response={k:v['response'][k] for k in ('depth','nodes','move','score_cp','tablebase') if k in v['response']}) for v in g['moves'][:len(c['prefix'])]]
    cases['g'+str(i)]=dict(case=c,game=dict(fen=g['fen'],moves=moves))
    if i<11:assert cases['g'+str(i)]==read(P/'cases.json')['g'+str(i)]
jobs=[{a:['g'+str(i) for i in ids] for a,ids in job.items()} for job in read(Q/'replay-plan.json')['lanes']]
for i,path in enumerate(sorted((T/'raw').glob('grade-*.json'))):
    g=read(path);j=g['index'];c=read(T/'timed-cases.json')[j]
    t=read(T/f'raw/timed-{j%2}-{j%6}.json')
    assert t['arm']=='pin'
    prev,=[x for x in t['rows'] if x['index']==j]
    played=prev['iterations'][-1]['move']
    if j==93:
        assert prev['partial'] and prev['move']!=played
        continue
    assert played==prev['move'] and played in g['scores']
    key='t'+str(j)
    cases[key]=dict(case=dict(**c,arm='pin',played=played),known=prev['iterations'],scores=g['scores'],ref=g['ref'])
    jobs[i%6].setdefault('pin',[]).append(key)
write(W/'cases.json',cases)
write(W/'plan.json',dict(jobs=jobs,fields=fields,state=read(P/'plan.json')['state'],files={n:sha(W/n) for n in ['cases.json','prepare.py','make.json','collect.py']},parent={n:sha(P/n) for n in ['prime.py','archive.py','probe.py','build.py']},design='Trace every main search reply to the played move across aspiration attempts including dropped lines. Focus on five previously graded misses g0 g1 g5 g7 g8. Other six failures and eight intended controls with fresh unrestricted reference checks. Separate transfer check on first pin completed depth for all previously graded TWIC disagreements except t93, whose partial move differed from its last completed iteration and lacked a grade for that iteration. Compare latest accepted, preceding four and earlier depths. Test prior best response, demoted prior best, and closest full-depth miss within 10 cp. Never use future results to nominate. Distinguish recognition from ability to help the root.'))

