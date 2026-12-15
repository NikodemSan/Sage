from pathlib import Path
r=Path(__file__).parent
s=(r.parent/'net4-incremental-pawn-key'/'bench.py').read_text(encoding='utf-8-sig').split('def run(mode):')[0]
s=s.replace('DEPTH = 16','DEPTH = 14').replace('    directory = ROOT / "engines" / arm','    directory = ROOT / "engines" / arm if arm!="trace" else ROOT.parent/"net4-quiet-budget"/"engines"/"pin"')
s=s.replace('str(directory / "__numba_cache__")','str(ROOT/"cache"/arm)')
s=s.replace('if not ctypes.windll','if not ctypes.windll')
s=s.replace('    arm = arm_for(lane, phase)','''    arm = ("pin","candidate","trace")[lane] if mode=="verify" else arm_for(lane, phase)''')
s=s.replace('    if mode == "warm":','''    if mode == "verify":
        assert sha(ROOT/"fixed-cases.json")==read("plan.json")["fixed_cases_sha256"]
        out=[]
        for i, case in enumerate(read("fixed-cases.json")):
            for variant in ((0,4) if arm=="trace" else ((0,) if arm=="pin" else (4,))):
                kw=dict(watch=(0,0,variant,0)) if arm=="trace" else {}
                engine.new_game();engine.sinfo[:]=0;engine.last_move=0
                for step,fen in enumerate(case["prefix"]):
                    if fen.split()[1]==case["fen"].split()[1] and len(case["prefix"])-step<=6:
                        engine.search(fen,60000,60000,max_depth=8,allow_rescue=False,**kw)
                    else:engine.set_position(fen)
                m,score,d=engine.search(case["fen"],60000,60000,max_depth=DEPTH,allow_rescue=False,**kw)
                assert not engine.last_info["stats"]["stop"]
                out.append(dict(index=i,policy=variant,move=m,depth=d,score=score,nodes=engine.last_info["stats"]["nodes"],
                                iterations=[[v["move"],v["depth"],v["score_cp"],v["nodes"]] for v in engine.last_info["iterations"]]))
        write(f"raw/check-{arm}.json",dict(seconds=loaded,arm=arm,rows=out,plan=sha(ROOT/"plan.json")))
        return
    if mode == "warm":''')
s=s.replace('        if mode != "warm":','        if mode == "timed":')
s=s.replace('    write(f"raw/{mode}-{phase}-{lane}-ready.json", dict(arm=arm))','    write(f"raw/{mode}-{phase}-{lane}-ready.json", dict(arm=arm,seconds=loaded))')
s=s.replace('    temporary = path.with_suffix(".tmp")','    assert not path.exists(),path\n    temporary = path.with_suffix(".tmp")')
s+='''
def checked():
    out={arm:read(f"raw/check-{arm}.json") for arm in (*ARMS,"trace")}
    assert all(v["plan"]==sha(ROOT/"plan.json") for v in out.values())
    for policy,arm in [(0,"pin"),(4,"candidate")]:
        assert out[arm]["rows"]==[v for v in out["trace"]["rows"] if v["policy"]==policy]
        assert len(out[arm]["rows"])==12
    print("All 24 control replays identical",flush=True)

if __name__=="__main__":
    plan=read("plan.json")
    assert all(sha(ROOT/k)==v for k,v in plan["scripts"].items())
    if sys.argv[1]=="worker":worker(sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))
    elif sys.argv[1]=="verify":
        run_phase("verify",0,(0,1,2));checked()
    elif sys.argv[1]=="timed":
        checked()
        for phase in range(4):run_phase("timed",phase,range(6))
'''
(r/'bench.py').open('x',encoding='utf8',newline='').write(s)

