from deep import *
def select():
    checked=results('check')
    extra=json.load(open('extra.json'))
    assert len(checked)==len(extra)
    primary=json.load(open('review.json'))
    rows=primary.copy()
    for c in extra:
        q=checked[c['id'],c['p']]
        if 'deep' not in q:continue
        c['gap'],c['s1']=diff(c,q)
        c['gap2'],c['s2']=diff(c,q['deep'])
        c['stable']=any(s-c['s1'][c['played']]>=70 and c['s2'][u]-c['s2'][c['played']]>=70 for u,s in c['s1'].items())
        print(c['id'],c['p'],c['arm'],c['gap'],c['gap2'],c['s2'],c['stable'])
        rows.append(c)
    print('cases, disagree, rechecked',len(extra),sum('moves' in q for q in checked.values()),len(rows)-len(primary))
    hits=[c for c in rows if c['stable']]
    for c in hits:c['group']='hit'
    for c in rows:
        if c['stable']:continue
        if c['lost'] and not any(h['id']==c['id'] for h in hits):
            c['group']='contrast'
            hits.append(c)
    hits.sort(key=lambda c:-c['n'])
    print('targets',[(c['id'],c['p'],c['group'],round(c['n']/1e6,1)) for c in hits])
    json.dump(hits,open('targets.json','x'),indent=1)
    json.dump(rows,open('rechecked.json','x'),indent=1)
if __name__=='__main__':select()
