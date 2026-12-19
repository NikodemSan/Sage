from survey import *
import difflib
with exclusive():
    assert __debug__ and ck()==read(R/'lock.json') and not (R/'selected.json').exists()
    old=(R/'survey.py').read_text(encoding="utf8")
    def once(s,a,b):
        assert s.count(a)==1,a
        return s.replace(a,b)
    text=old.replace("R/'lock.json'","R/'lock2.json'").replace("['lock.json','scan-files.json'","['lock2.json','scan-files.json'")
    text=once(text,"'survey.py'),mode,str(cpu)","'survey2.py'),mode,str(cpu)")
    text=once(text,"return dict(plan=","return dict(correction=sha(R/'correction.json'),updated=sha(R/'survey2.py'),plan=")
    text=once(text,"maximum<budget and trace[-1]['mate'] is None","maximum<budget and trace[-1]['mate'] is None and trace[-1]['depth']!=245")
    text=once(text,"assert old['round']==i and old['lock']==digest", """original=read(R/'correction.json')
                if mode=='scan' and str(i) in original['kept']:
                    assert sha(dest)==original['kept'][str(i)]
                    expected=original['old']
                else:expected=digest
                assert old['round']==i and old['lock']==expected""")
    initial={str(i):sha(path('scan',i)) for i in range(1,361) if path('scan',i).exists()}
    for n in initial:assert unpack(path('scan',int(n)))['lock']==sha(R/'lock.json')
    errors={p.name:sha(p) for p in RAW.glob('early-*.gz')}
    assert errors
    correction=dict(old=sha(R/'lock.json'),kept=initial,errors=errors,
                    note=sha(R/'CORRECTION.md'),repair=sha(R/'repair.py'))
    p=R/'survey2.py'
    if not p.exists():
        with p.open('x',encoding='utf8',newline='\n') as f:f.write(text)
    assert p.read_text(encoding="utf8")==text
    store(R/'correction.json',correction)
    print(len(initial),'complete,',len(errors),'early returns')
    print(''.join(difflib.unified_diff(old.splitlines(True),text.splitlines(True),n=0)))
