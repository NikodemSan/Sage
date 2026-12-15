from verify import *
import statistics as st
def check():
    a=read('anchor')
    for win,n in [(True,10),(False,3)]:
        byid={k:[r['cp'] for r in a if r['id']==k] for k in {r['id'] for r in a if r['win']==win}}
        assert all(len(x)==6 for x in byid.values()) and sum(min(x)>=100 for x in byid.values())==n
    report=json.load(open('decisions.json'))
    errors=report[:10]
    assert len(report)==20 and len({r['id'] for r in errors})==7
    assert sum(r['change']['fresh']>=70 for r in errors)==7
    assert sum(r['change']['triple']>=70 for r in errors)==2
    assert sum(r['arm']=='scale812' and r['change']['fresh']>=70 for r in errors)==1
    assert all(max(r['scores'].values())-r['scores'][r['choices']['played']]>=100 for r in errors)
    assert all(r['choices']['fresh']==r['choices'].get('neither',r['choices']['fresh']) for r in errors)
    assert sum(r['choices']['fresh']!=r['choices']['played'] for r in report[10:])==2
    warm=read('warm')
    assert len(warm)==176 and all(r['exact'] for r in warm)
    losses=[]
    for w in warm:
        if not w['triple']:continue
        c,=[r for r in read('cold') if all(w[k]==r[k] for k in ('id','p','arm')) and r['m']==1]
        assert c['n']==w['logged']['nodes'] and w['triple']['n']==3*c['n']
        assert c['it'][-1]['move']==c['u']
        if c['u']!=w['base']['u']:assert w['base']['it'][c['d']-1]['move']!=c['u']
        losses.append(w['base']['d']-c['d'])
    assert st.median(losses)==2
    print('All counts and depth checks passed')
if __name__=='__main__':check()
