from scout import *
if __name__=='__main__':
    assert sha(W/'scout.py')==read(W/'scout.json')['script']
    write(W/'boundary.json',dict(script=sha(Path(__file__)),scout=sha(W/'scout.py'),edges=[16,-50,-60,-61,-62,-63,-100],design='Post hoc. At fxe3 fix White high 27 and vary low around minus 61. Repeat suppressing first multi-cut on the same Qxb4 key only. Check if active and grade complete move, not just scout.'))
    src=(W/'scout.py').read_text()
    start=src.index('    tests={')
    stop=src.index('    out={}',start)
    src=src[:start]+"""    f=pos+108
    assert t[f,2]==neg and t[f,15]==1 and t[f,4]==18
    tests={'base':(None,0)}
    for edge in read(W/'boundary.json')['edges']:
        for skip in [0,2]:
            tests[f'{edge}_{skip}']=((f,1,-27,-edge),skip)
"""+src[stop:]
    src=src.replace('raw/scout-','raw/boundary-').replace("sha(W/'scout.json')","sha(W/'boundary.json')")
    context={'__name__':'boundary_inner'}
    exec(compile(src,'scout.py','exec'),context)
    context['worker'](1,['g5'])

