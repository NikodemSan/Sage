from pathlib import Path
import os, zipfile, hashlib, json, shutil, subprocess, sys, tempfile, collections, statistics
root=Path(__file__).resolve().parent
desktop=root/'evidence'
laptop=root.parent/'net4-data-rebuild/thinkpad-v9'
archive=root/'thinkpad-return.zip'
if not archive.exists():
    shutil.copyfile(Path(os.environ['LOCALAPPDATA'])/'Sage Desktop Link/results/epoch4-v9-thinkpad.zip',archive)
def read(p):
    return json.loads(p.read_bytes())
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def audit(folder,out):
    p=read(out/'plan.json')
    assert digest(out/'plan.json')==digest(folder/'evidence/plan.json')
    assert read(out/'job-status.json')['status']=='verified'
    control=read(desktop/'plan.json')
    for k in ['timing','weights','files','source','import_limit_ms']:
        assert p[k]==control[k]
    summary=read(out/'SUMMARY.json')
    assert summary['plan_sha256']==digest(out/'plan.json')
    args=[sys.executable,'-B',str(folder/'runner.py')]
    imports=collections.defaultdict(list)
    errors=collections.Counter()
    games=[]
    moves=0
    fallbacks=0
    for cpu in p['lanes']:
        lane=out/f'cpu{cpu}'
        replay=json.loads(subprocess.check_output(args+['verify',str(folder/'engines'),str(out),str(cpu)],cwd=folder))
        assert replay==read(lane/'verification.json')
        games+=replay['games']
        for line in (lane/'match.jsonl').read_bytes().splitlines():
            event=json.loads(line)
            if event['event']=='init':
                imports[event['engine']].append(event['elapsed_ms']/1000)
                if not event['accepted']:
                    assert event['error']=='init_timeout'
                    errors[event['engine']]+=1
            if event['event']=='move':
                assert event['failure'] is None
                moves+=1
                fallbacks+=int(event['response'].get('fallback',False))
    assert json.loads(subprocess.check_output(args+['summary',str(out)],cwd=folder))==summary
    assert len(games)==p['games_planned']==len(set(g['round'] for g in games))
    blocks=collections.defaultdict(dict)
    results=collections.defaultdict(collections.Counter)
    for g in games:
        arm=g['arm']
        color='white' if g['white']==arm else 'black'
        block=blocks[g['opening']]
        assert (arm,color) not in block
        block[arm,color]=g['score']
        if g['termination']=='init_failure':
            results['both_failed' if g['result']=='void' else 'forfeit'][arm]+=1
        else:
            results[arm+'_'+color][{1:'win',.5:'draw',0:'loss'}[g['score']]]+=1
    assert all(len(b)==4 for b in blocks.values())
    deltas={name:sum(val if arm=='epoch4' else -val for (arm,color),val in b.items())
            for name,b in blocks.items() if all(v is not None for v in b.values())} if not errors else {}
    return dict(games=len(games),moves=moves,fallbacks=fallbacks,results=results,
                imports={k:dict(count=len(t),timeouts=errors[k],max_s=max(t),median_s=statistics.median(t)) for k,t in imports.items()},
                opening_point_differences=deltas,plan_sha256=digest(out/'plan.json'))
with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    out=Path(tmp)
    for name in ['plan.json','SUMMARY.json','job-status.json']+[f'cpu{cpu}/{file}' for cpu in (0,2) for file in ('match.jsonl','match.pgn','verification.json')]:
        path=out/name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(z.read(name))
    result=dict(desktop=audit(root,desktop),thinkpad=audit(laptop,out),archive_sha256=digest(archive))
    print(json.dumps(result,indent=2))
    (root/'replay-audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
