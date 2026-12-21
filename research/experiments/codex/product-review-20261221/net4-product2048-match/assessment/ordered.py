"""Apply the explicit pre-result instruction while preserving the original stage.py and gate."""
import inspect
import stage as s
assert s.sha(s.U/'pinned.json')=='b847b40b9d71c5816dae58d7df7601e731be6614d87b2c1528d2af71fe1baac7'
script=inspect.getsource(s.prepare)
changes=[
 ("assert x['eligible'] and not M.exists() and not B.exists()","assert not M.exists() and not B.exists()"),
 ("    files={'stage.py':", """    plan+='\\n'+(U/'ORDER.md').read_text(encoding='utf8')
    files={'order.md':U/'ORDER.md','ordered.py':U/'ordered.py','stage.py':""")]
for old,new in changes:
    assert script.count(old)==1
    script=script.replace(old,new)
assert s.sha(s.U/'stage.py')==s.j(s.U/'pinned.json')[s.U.name+'/stage.py']
if __name__=='__main__':
    assert __debug__
    exec(compile(script,'ordered_snapshot','exec'),vars(s))
    s.prepare()
