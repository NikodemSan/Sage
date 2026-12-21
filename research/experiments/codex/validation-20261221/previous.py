"""Collect all prior starting FENs in the frozen review and hash the already tested panels."""
from pathlib import Path
import hashlib
import json
import sys

D=Path(__file__).resolve().parent
R=D.parent
Z=R/'sage-public-research/research/experiments/codex/strategy-20261221'
sys.path.insert(0,str(Z))
from games import load,records


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def key(fen):
    return ' '.join(fen.split()[:4])


def main():
    rows=[r for group in load().values() for data in group for r in records(data)]
    assert len(rows)==6811
    positions={key(r['FEN']) for r in rows if r.get('FEN')}
    prev=R/'net4-product-validation/confirmation/opening-audit.json'
    assert sha(prev)=='df931cf83c732182427338d733b8763944b3e29773bfaa4b3a4202a7ce81b3b4'
    meta=json.loads(prev.read_bytes())
    inherited={key(s) for s in meta['excluded']}|{key(a['fen']) for a in meta['audit']}
    assert len(inherited)==6395
    out=dict(review={k:sha(Z/k) for k in ['games.py','inventory.py','games-objects.tsv']},
             reviewed_records=len(rows),headers_with_fen=sum(bool(r.get('FEN')) for r in rows),
             previous_panel=sha(prev),prior_panel_count=len(inherited),
             unique_fens=len(positions),additional=len(positions-inherited),
             excluded=sorted(inherited|positions))
    b=(json.dumps(out,indent=1,sort_keys=True)+'\n').encode()
    p=D/'previous.json'
    if p.exists():
        assert p.read_bytes()==b
    else:
        p.write_bytes(b)
    print({k:v for k,v in out.items() if k!='excluded'},len(out['excluded']),sha(p))


if __name__=='__main__':
    main()
