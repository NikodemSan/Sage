"""Inventory all tracked blobs at the frozen branch tips, reading evidence by object ID."""
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
from collections import Counter, defaultdict

HERE = Path(__file__).resolve().parent
REF = json.loads((HERE / 'refs.json').read_bytes())
PRIMARY = 'codex/ryzen-net4-research'
ORDER = [PRIMARY, 'main'] + sorted(set(REF) - {PRIMARY, 'main'})
PREFIX = 'research/experiments/codex/'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=HERE)


def save(name, data):
    dest = HERE / name
    if isinstance(data, str):
        buf = data.encode()
    else:
        buf = (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if dest.exists():
        if dest.read_bytes() != buf:
            raise ValueError('Different result at ' + name)
    else:
        dest.open('xb').write(buf)


def table(name, columns, rows):
    f = io.StringIO()
    w = csv.writer(f, delimiter='\t', lineterminator='\n')
    w.writerow(columns)
    w.writerows(rows)
    save(name, f.getvalue())


def files(ref):
    for record in git('ls-tree','-lrz','--full-tree',ref).split(b'\0'):
        if not record:
            continue
        start, path = record.split(b'\t',1)
        mode, kind, oid, size = start.split()
        if kind == b'blob':
            yield path.decode(), oid.decode(), int(size)


def stream(oids):
    proc = subprocess.Popen(['git','cat-file','--batch'], cwd=HERE, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for oid in oids:
            proc.stdin.write(oid.encode()+b'\n')
            proc.stdin.flush()
            first, kind, n = proc.stdout.readline().split()
            assert first.decode() == oid and kind == b'blob'
            data = proc.stdout.read(int(n))
            assert len(data)==int(n) and proc.stdout.read(1)==b'\n'
            assert hashlib.sha1(b'blob '+n+b'\0'+data).hexdigest()==oid
            yield oid, data
    finally:
        proc.stdin.close()
        assert proc.wait()==0


def kind(path):
    n = path.lower()
    if n.endswith(('.pgn','.pgn.gz')):return 'pgn'
    if n.endswith('.md'):return 'markdown'
    if n.endswith(('.py','.cu','.cu.inc','.c','.cpp','.sh','.ps1','.cmd')):return 'code'
    if n.endswith(('.npz','.npy','.pt','.bin','.rtbw','.rtbz')):return 'weights, arrays or tables'
    if n.endswith(('.json','.jsonl','.log','.csv','.tsv','.txt','.out','.jsonl.gz','.tsv.gz','.json.gz')):return 'records'
    if n.endswith(('.tar.gz','.tgz','.gz','.zip')):return 'other archives'
    return 'other'


def catalog():
    refs, unique, choices = {}, {}, defaultdict(list)
    for name in ORDER:
        count = Counter()
        for path, oid, size in files(REF[name]):
            count[kind(path)] += 1
            if oid in unique:
                assert unique[oid][2]==size
            else:
                unique[oid] = (name, path, size)
            if (kind(path) in ('pgn','markdown') or path.endswith('match-pgns.tar.gz')):
                choices[oid].append((name,path))
        refs[name]=dict(count)
    return refs, unique, choices


def main():
    refs, unique, choices = catalog()
    docs, words = [], 0
    for oid, data in stream(sorted(choices)):
        entries=choices[oid]
        name,path=entries[0]
        if not path.lower().endswith('.md'):continue
        s=data.decode('utf-8-sig','replace')
        words += len(s.split())
        docs.append((name,path,len(entries),len(data),oid))
    totals=Counter(kind(path) for _,path,_ in unique.values())
    # Compare the snapshots with game files reachable anywhere in the frozen histories.
    reachable = set()
    for row in git('rev-list','--objects',*REF.values()).splitlines():
        if row.lower().endswith((b'.pgn',b'.pgn.gz')):
            reachable.add(row.partition(b' ')[0].decode())
    versions=sorted(reachable-set(choices))
    rows=dict(tips=refs,unique_blobs=len(unique),distinct_md=len(docs),markdown_words=words,
              uncompressed_git_blob_bytes=sum(s for _,_,s in unique.values()),types=totals,
              pgn_history_outside_tip_inventory=versions)
    save('inventory.json',rows)
    table('documents.tsv',('branch','path','occurrences','bytes','blob'),sorted(docs))
    table('games-objects.tsv',('branch','path','blob','occurrences'),
          sorted((v[0][0],v[0][1],h,len(v)) for h,v in choices.items() if not v[0][1].lower().endswith('.md')))
    print(len(refs),len(unique),dict(totals),len(docs),len(versions))


if __name__=='__main__':
    assert __debug__
    main()
