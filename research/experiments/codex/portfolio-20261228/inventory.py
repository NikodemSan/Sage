"""Inventory all tracked blobs at the frozen branch tips, reading evidence by object ID."""
import sys
import os
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
from collections import Counter, defaultdict

HERE = Path(__file__).resolve().parent
REPO=Path(sys.argv[1]).resolve()
GIT=['git','-c','safe.directory='+REPO.as_posix()]
REF = json.loads((HERE / 'refs.json').read_bytes())
PRIMARY = 'codex/ryzen-net4-research'
ORDER = [PRIMARY, 'main'] + sorted(set(REF) - {PRIMARY, 'main'})
PREFIX = 'research/experiments/codex/'


def git(*args):
    return subprocess.check_output([*GIT, *args], cwd=REPO)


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
    proc = subprocess.Popen([*GIT,'cat-file','--batch'], cwd=REPO, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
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


def family(path,ref):
    if not path.startswith(PREFIX):
        return ('legacy/' if path.startswith('research/experiments/claude/') else 'other/')+ref
    parts=PurePosixPath(path[len(PREFIX):]).parts
    ix=next((i for i,p in enumerate(parts[:-1]) if p.startswith('net4-')),None)
    if ix is not None:return '/'.join(parts[:ix+1])
    return '/'.join(parts[:2]) if parts[0]=='ryzen' else parts[0]

def text_hash(s):
    return hashlib.sha256(s.replace('\r\n','\n').rstrip().encode()).hexdigest()

def local_audit(where,mdhash):
    # Local mirror gap check only. Publish counts, no private logs or transcripts.
    rows=[]
    for folder in sorted(where.glob('net4-*')):
        if not folder.is_dir() or folder==HERE or folder.name=='net4-open-review':continue
        if 'thinkpad' in folder.name or folder.is_symlink():continue
        docs=known=allfiles=size=games=game_size=0
        missing=[]
        for directory, sub, names in os.walk(folder):
            sub[:]=[p for p in sub if p.lower() not in
                    ('.git','.venv','__pycache__','__numba_cache__','venv','thinkpad','node_modules')
                    and 'thinkpad' not in p.lower() and not os.path.isjunction(os.path.join(directory,p))]
            for n in names:
                f=Path(directory)/n
                if f.is_symlink() or not f.is_file():continue
                count=f.stat().st_size
                size+=count
                allfiles+=1
                if n.endswith(('.pgn','.pgn.gz')):
                    games+=1
                    game_size+=count
                if not n.lower().endswith('.md') or n.upper() in ('AGENTS.MD','CLAUDE.MD'):continue
                docs+=1
                if text_hash(f.read_text(encoding='utf-8-sig',errors='replace')) in mdhash:
                    known+=1
                else:
                    missing.append(f.relative_to(folder).as_posix())
        rows.append([folder.name,allfiles,size,games,game_size,docs,known,len(missing)])
        if missing:print('review privately',folder.name,len(missing),missing[:6])
    table('desktop.tsv',('experiment','files','bytes','pgn_files','pgn_bytes','markdown','in_catalogue','unmatched'),rows)
    print('Local experiment directories',len(rows),*[sum(row[i] for row in rows) for i in range(1,8)])

def main():
    refs, unique, choices = catalog()
    docs, words = [], 0
    mdhash=set()
    families=defaultdict(lambda:Counter())
    for oid,(ref,path,size) in unique.items():
        key=family(path,ref)
        families[key]['bytes']+=size
        families[key][kind(path)]+=1
    categories=('markdown','code','records','weights, arrays or tables','pgn','other archives','other','bytes')
    table('evidence.tsv',('group',*categories),[(k,*(row[col] for col in categories)) for k,row in sorted(families.items())])
    table('networks.tsv',('branch','path','bytes','blob'),
          sorted((ref,path,size,oid) for oid,(ref,path,size) in unique.items() if path.lower().endswith(('.npz','.pt'))))
    for oid, data in stream(sorted(choices)):
        entries=choices[oid]
        name,path=entries[0]
        if not path.lower().endswith('.md'):continue
        s=data.decode('utf-8-sig','replace')
        words += len(s.split())
        mdhash.add(text_hash(s))
        docs.append((name,path,len(entries),len(data),oid))
    if len(sys.argv)>2:local_audit(Path(sys.argv[2]),mdhash)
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
