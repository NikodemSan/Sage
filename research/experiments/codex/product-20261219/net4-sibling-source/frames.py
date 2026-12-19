"""Range request and CPU processing. Frames are immutable once their markers commit."""
import ctypes
from pathlib import Path

import pairs as p
import policy as d
from pairs import atomic, check, digest, np, read, save, sha

def span(task, request):
    """Sample target-inclusive compressed frame, with 4 MiB reads as in sample.span."""
    target = task['target']
    begin = end = min(target+16, p.size)
    buf = b''
    ranges = []
    def part(a,b):
        response = request(a,b)
        check(len(response)==b-a, 'short range')
        ranges.append([a,b])
        return response
    while target-begin < d.MAX_FRAME:
        lo = max(0, begin-4*d.MiB)
        buf = part(lo,begin) + buf
        begin = lo
        i = buf.rfind(p.header, 0, target-begin+len(p.header))
        if i < 0:
            if not begin:
                break
            continue
        start = begin+i
        n = 12+int.from_bytes(buf[i+8:i+12],'little')
        check(12<n<=d.MAX_FRAME and start<=target<start+n<=p.size, 'frame boundary')
        data = buf[i:i+n]
        if start+n > end:
            data += part(end, start+n)
        check(len(data)==n, 'incomplete frame')
        meta = dict(task=task,start=start,bytes=n,sha256=digest(data),payload=digest(data[12:]),
                    ranges=ranges,wire=sum(b-a for a,b in ranges))
        d.validate_span(task,meta)
        return data,meta
    raise p.DataError('no frame header')

def paths(dest, task):
    prefix = dest/f"{task['i']:03d}"
    return tuple(prefix.with_suffix(x) for x in ('.zst','.archive.json','.npz','.json'))

def fetch(dest, task, request):
    raw, marker, _, _ = paths(dest,task)
    if marker.exists():
        meta = read(marker)
        d.validate_span(task,meta)
        check(raw.stat().st_size==meta['bytes'] and sha(raw)==meta['sha256'], 'resume raw')
    else:
        data,meta = span(task,request)
        atomic(raw, lambda f: f.write(data))
        save(marker,meta)
    return meta

def initialize(cpus):
    if hasattr(ctypes, 'windll'):
        mask = 1<<cpus.get(timeout=15)
        k = ctypes.windll.kernel32
        pseudo = ctypes.c_void_p(-1)
        check(k.SetPriorityClass(pseudo,0x4000) and k.SetProcessAffinityMask(pseudo,mask),
              'worker affinity')

def result(dest, task, meta):
    _, _, arrays, marker = paths(dest,task)
    stored = read(marker)
    check(stored['archive']==meta and sha(arrays)==stored['sha256'], 'frame output digest')
    return stored

def convert(dest, task, meta):
    raw, source, arrays, marker = paths(dest,task)
    if marker.exists():
        return result(dest,task,meta)
    data = raw.read_bytes()
    check(digest(data)==meta['sha256'] and meta==read(source), 'frame input mismatch')
    d.validate_span(task,meta)
    plain = p.decode(data)
    check(0 < len(plain) <= 40*d.MiB, 'unexpected frame expansion')
    rows, keys, lines, counts = p.candidates(plain)
    check(0 < len(rows) <= 65536 and counts['complete'] > 0, 'unsupported frame yield')
    check(np.array_equal(p.packed_keys(rows.reshape(-1,36)),keys[:,1:].reshape(-1)), 'row keys')
    check(np.all(lines[1:]>lines[:-1]), 'line order')
    # Independent reference checks on eight accepted choices per downloaded frame.
    raw_lines = plain.split(b'\n')
    for j in np.linspace(0,len(rows)-1,min(8,len(rows)),dtype=int):
        obj = p.json.loads(raw_lines[lines[j]])
        e = p.sorted_candidate(obj,p.Counter())
        ref = p.baseline(obj,e)
        check(ref and np.array_equal(rows[j],ref[0]) and
              np.array_equal(keys[j],np.asarray(ref[1],'<u8')), 'per-frame reference')
    atomic(arrays, lambda f: np.savez(f, rows=rows, keys=keys, lines=lines))
    out = dict(archive=meta, plain=digest(plain), plain_bytes=len(plain), counts=counts,
               sha256=sha(arrays))
    save(marker,out)
    return out

def gather(dest, records):
    """Keep one output block and one frame resident. The files remain source ordered."""
    n = sum(rec['counts']['pair'] for rec in records)
    rows = np.empty((n,2,36),'<i2')
    keys = np.empty((n,3),'<u8')
    loc = np.empty((n,2),'<u4')
    start = 0
    for rec in records:
        archive = rec['archive']
        t = archive['task']
        check(result(dest,t,archive)==rec, 'changed frame')
        arrays = paths(dest,t)[2]
        stop = start + rec['counts']['pair']
        with np.load(arrays, allow_pickle=False) as b:
            rows[start:stop], keys[start:stop] = b['rows'], b['keys']
            loc[start:stop,0], loc[start:stop,1] = t['i'], b['lines']
        start = stop
    check(start==n and (loc[:,1] > 0).all(), 'provenance')
    return rows, keys, loc
