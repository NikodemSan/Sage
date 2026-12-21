"""Run from this directory with Python 3.12+. Optional unpacking writes to a new directory."""
from pathlib import Path
import argparse, csv, gzip, hashlib, io, tarfile
from collections import defaultdict
root=Path(__file__).resolve().parent
def safe(base,relative):
    p=base/relative
    if p.is_symlink() or not p.resolve().is_relative_to(base.resolve()):
        raise ValueError(relative)
    return p
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
def check(dest=None):
    lines=(root/'SHA256SUMS').read_text(encoding='utf8').splitlines()
    for line in lines:
        h,k=line.split('  ',1)
        if digest(safe(root,k))!=h:
            raise ValueError('checksum mismatch '+k)
    with gzip.open(root/'manifest.tsv.gz','rt',encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    if dest is not None:
        dest.mkdir(parents=True,exist_ok=False)
    def verify(row,content):
        if len(content)!=int(row['public_bytes']) or hashlib.sha256(content).hexdigest()!=row['public_sha256']:
            raise ValueError('payload mismatch '+row['source'])
        if dest is not None:
            out=safe(dest,row['source'])
            out.parent.mkdir(parents=True,exist_ok=True)
            with out.open('xb') as f:f.write(content)
    bundles=defaultdict(dict)
    for row in rows:
        path,sep,member=row['stored_at'].partition('#')
        if sep:
            bundles[path][member]=row
        else:
            data=safe(root,path).read_bytes()
            if path==row['source']+'.gz':data=gzip.decompress(data)
            verify(row,data)
    for path,entries in bundles.items():
        with tarfile.open(safe(root,path),mode='r|gz') as archive:
            for member in archive:
                if not member.isfile():raise ValueError(member.name)
                verify(entries.pop(member.name),archive.extractfile(member).read())
        if entries:raise ValueError('missing archive members '+path)
    print(len(lines),'stored checksums and',len(rows),'published source files verified')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--unpack',type=Path,help='restore public copies under a new directory')
    check(parser.parse_args().unpack)
