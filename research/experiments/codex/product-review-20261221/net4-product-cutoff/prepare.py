"""Use the existing local fixed-node scaffold. Replace only the experimental code and counters."""
from pathlib import Path
import hashlib,ast
R=Path(__file__).resolve().parent
A=R.parent/'net4-product-search-audit'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def old(f,h):
    assert sha(A/f)==h
    return (A/f).read_text(encoding='utf8')
def put(f,s):
    ast.parse(s)
    (R/f).open('x',encoding='utf8',newline='\n').write(s)
def splice(v,start,end,body):
    assert v.count(start)==1
    i=v.index(start);j=v.index(end,i+len(start))
    return v[:i]+body+v[j:]
g=old('build.py','f329c71791c53e3f24bbf3166f30e57642cd325c83f5911581ca9f6ed2d1af3b')
g=splice(g,'INPUTS =','CPUS =','INPUTS = ("PLAN.md","prepare.py","build.py","sanity.py","policy.py","screen.py","analyse.py")\n')
g=splice(g,'DIAGNOSTICS =','def sha','DIAGNOSTICS = ("q_candidates","q_change","q_cp","r_candidates","r_change","r_cp")\n\n')
code='''def patch(engine,search,probe):
    en=engine
    z=one(search,'MATE = 30000', "@njit(cache=False, inline='always')\\n"+(R/'policy.py').read_text(encoding='utf8')+"\\nMATE = 30000")
    if probe:
        en=one(en,"        self.sinfo[:] = 0","        self.sinfo[:] = 0\\n        self.sinfo[12] = self.node_cap\\n        self.sinfo[13] = self.arm_code")
        z=one(z,'SI_SIZE = 12',f'SI_SIZE = {14+len(DIAGNOSTICS)}')
        z=one(z,'    sinfo[SI_CHECK] += 1', """    if sinfo[12] and sinfo[SI_NODES] >= sinfo[12]:
        sinfo[SI_STOP] = 1
        return
    sinfo[SI_CHECK] += 1""")
    for marker,var,pos in (('        if stand >= beta:', 'stand',14),
           ('        if depth <= RFP_DEPTH and static_eval - (RFP_MARGIN * depth - (RFP_IMPROVING if improving else 0)) >= beta and static_eval < MATE_BOUND:', 'static_eval',17)):
        expr=f"cutoff_value({var}, beta, tt_hit and tt_score == {var}, MATE_BOUND)"
        extra=f"            {var} = {expr}"
        if probe:
            extra=f"""            if sinfo[13] != 0:
                reduced_bound = {expr}
                sinfo[{pos}] += 1
                if reduced_bound != {var}:
                    sinfo[{pos+1}] += 1
                    sinfo[{pos+2}] += {var} - reduced_bound
                if sinfo[13] == 1:
                    {var} = reduced_bound"""
        z=one(z,marker,marker+"\\n"+extra)
    return en,z


'''
g=splice(g,'def patch(', 'def source(',code)
g=g.replace('if name == "zengine.py":','if name == "zengine.py" and arm == "probe":').replace('== ["zengine.py", "zsearch.py"]','== (["zengine.py", "zsearch.py"] if arm=="probe" else ["zsearch.py"])')
put('build.py',g)
s=old('screen.py','3f0d281ae852814729f2cffb480b99707714873397b3694be126de76f5ace52b')
s=splice(s,'    if dest != BASE:', '    return e, versions', '''    if dest != BASE:
        from sanity import check
        from policy import cutoff_value
        assert check(zs.cutoff_value)==check(cutoff_value)
''')
s=s.replace('    # The extra stack column is ephemeral instrumentation. Original four columns must match.','    # Include every original search array, ignoring diagnostic scalars.')
s=splice(s,'    probe = zs.SI_SIZE','    e.new_game()', '''    probe = zs.SI_SIZE == 14 + len(DIAGNOSTICS)
    if probe:
        e.node_cap = cap
        e.arm_code = {"control":0, "trial":1,"passive":2}[kind]
    else:
        assert not cap and kind != "passive"
''')
s=splice(s,'        count = dict(zip(DIAGNOSTICS', '        if kind == "control":', '''        count = dict(zip(DIAGNOSTICS, map(int,e.sinfo[14:]), strict=True))
        for group in ("q","r"):
            assert 0<=count[group+"_change"]<=count[group+"_candidates"]
            assert count[group+"_cp"]>=count[group+"_change"]
''')
s=splice(s,'        if height >= 4:', '    return out','')
s=s.replace('counts["samples"] > 0 and counts["nonzero_prior"] > 0','counts["q_change"] > 0 and counts["r_change"] > 0')
s=s.replace('d["trial"]["diagnostics"]["changed_entry"]','d["trial"]["diagnostics"]["q_change"]')
s=s.replace('        if (R / "verified.json").exists():','        assert read(R/"sanity.json")["lock"]==sha(LOCK)\n        if (R / "verified.json").exists():')
assert 'height' not in s and 'signal_update' not in s
put('screen.py',s)
a=old('analyse.py','1044fa0e7f019cf36d1c01243a0b20d1f660bd8546ea8e0fcc48ec2fa4d16f34')
put('analyse.py',a.replace('Product 1024 quiet history','Product 1024 speculative cutoff margins'))
