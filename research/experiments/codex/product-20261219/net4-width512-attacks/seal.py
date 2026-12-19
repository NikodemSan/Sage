from features import *
F=D/'net4-width512-frontier'
I=D/'net4-width512-influence'
files=[*R.glob('*.*'), W/'sl_spec.py',W/'test.json',net,W/'fast/run-4/verified.json',W/'fast/blocks.json',S/'data/manifest.json',F/'trace.json',*F.glob('sf*.jsonl'),I/'rows.json',*I.glob('sf-*.jsonl')]
(R/'sha256.json').write_text(json.dumps({p.relative_to(D).as_posix():sha(p) for p in files if p.name!='sha256.json'},indent=1))
