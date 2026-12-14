from scout import *
def run_sweep():
    assert sha(W/'scout.py')==read(W/'scout.json')['script']
    # Reuse the identical verified full-aspiration harness. Only change the arms and output names.
    src=(W/'scout.py').read_text()
    start=src.index('    tests={')
    stop=src.index('    out={}',start)
    src=src[:start]+"""    f=pos+108
    assert t[f,2]==neg and t[f,15]==1 and t[f,4]==18
    tests={'base':(None,0)}
    for edge in read(W/'edge.json')['edges']:
        tests[str(edge)]=((f,1,-27,-edge),0)
"""+src[stop:]
    src=src.replace('raw/scout-','raw/edge-').replace("sha(W/'scout.json')","sha(W/'edge.json')")
    context={'__name__':'edge_inner'}
    exec(compile(src,'scout.py','exec'),context)
    context['worker'](1,['g5'])
if __name__=='__main__':
    write(W/'edge.json',dict(script=sha(Path(__file__)),scout=sha(W/'scout.py'),edges=[25,16,2,1,0,-1,-2,-10,-25,-50,-100,-200,-400,-32000],design='Post hoc sensitivity of g5 33.fxe3 only. Hold high edge +27 fixed in White coordinates. Check either side of TT score zero and several larger margins. Finish original PVS including re-search. No margin selection.'))
    run_sweep()

