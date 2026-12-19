"""Pinned validation exclusions, exact placement+STM matching and corpus overlap checks."""
from collections import Counter
from functools import lru_cache
from pathlib import Path

from pairs import BASE, LABEL, check, read, sha, digest, save, save_array, packed_keys
from pairs import chess, np, fen_key, key, codes

SCALE = BASE / 'net4-scale812/data'
MANIFEST = 'da9eab5778a918329345942b50718a91c6bd5483861ebd724af333bc7db3bea0'
VALID = '34dd0396174eb84bc13ee7c53c924cdd50775184ab44cd04b19afcb34a02c406'
LABELS = '945695a62928e0531f3ec491fe6a0512f9bdda7f148f0408bfdab804bf64d769'
HOLDINGS = [
    'net4-sibling-labels/probes.json',
    'net4-product1024/test.json',
    'net4-width512-depth-rows/roots.json',
    'net4-width512-common/screen.json',
    'net4-width512-phase/Stage1/sample.json',
    'net4-width512-frontier/trace.json',
    'net4-product1024-match/opening-audit.json',
    'net4-width512-120p05/opening-audit.json',
    'net4-width512-validation/confirmation/opening-audit.json',
    'net4-width512-validation/transfer/opening-audit.json',
    'net4-product-validation/confirmation/opening-audit.json',
]

def independent_count():
    panel = BASE/'net4-product-validation'
    pins = read(panel/'sha256.json')
    for name in ('verified.json','confirmation/opening-audit.json','PLAN.md','select_starts.py'):
        check(sha(panel/name) == pins[name], 'independent confirmation panel changed')
    result = read(panel/'verified.json')['confirmation']
    check(result['selected']==180 and result['audited']>=180 and result['excluded']==5915,
          'independent confirmation size')
    return result['audited']

def inputs():
    p = SCALE/'manifest.json'
    check(sha(p) == MANIFEST, '812M manifest pin')
    m = read(p)
    check(m['validation']['sha256'] == VALID and m['positions'] == 811597824, 'legacy data')
    check(len(m['train']) == 288 and len({r['file'] for r in m['train']}) == 288, 'shard set')
    hashes = {name:sha(BASE/name) for name in HOLDINGS}
    check(hashes[HOLDINGS[0]] == LABELS and
          hashes[HOLDINGS[1]] == 'bc4ee21d3f80346a2cfe179212eb1bd0413b5d24d40b89c063f1bbaa0984e2f9',
          'pinned probe or external test changed')
    return dict(manifest=MANIFEST, validation=VALID, holdings=hashes,
                independent_audited=independent_count())

def children(b, moves):
    yield key(codes(b), int(not b.turn))
    for m in sorted(set(moves)):
        b.push_uci(m)
        yield key(codes(b), int(not b.turn))
        b.pop()

def screen_keys(r):
    moves = set(r['m'].values()) | set(r['prior']) | set(r['need'])
    for line in r['leaders'].values():
        moves.update(line)
    return children(chess.Board(r['fen']), moves)

def protected():
    """All validation, diagnostic and opening positions. Return keys grouped by source."""
    groups = {}
    p = SCALE/'3-00.bin'
    check(sha(p) == VALID, 'original validation data changed')
    data = np.fromfile(p, '<i2').reshape(262144,40)
    orig = data[:, :4].copy().view('<u8').ravel()
    for i in range(0, len(data), 16384):
        rows = data[i:i+16384,4:].copy()
        rows[:,35] &= 255
        check(np.array_equal(packed_keys(rows), orig[i:i+len(rows)]), 'validation key format')
    groups['validation'] = np.unique(orig)
    check(len(groups['validation']) == 262144, 'validation distinct boards')
    del data, orig

    fen = lru_cache(maxsize=40000)(fen_key)
    def add(name, keys):
        groups[name] = np.array(sorted(set(keys)), dtype='<u8')
        check(len(groups[name]) > 0, f'missing {name}')
    probes = read(BASE/HOLDINGS[0])
    add('probes', (fen(f) for r in probes for f in (r['fen'], r['child'][0][0], r['child'][1][0])))
    check(len(groups['probes']) == 4608, 'probe count')
    test = read(BASE/HOLDINGS[1])
    check(len(test) == 837, 'external count')
    add('external', (fen(r['fen']) for r in test))
    depth = read(BASE/HOLDINGS[2])
    check(len(depth) == 120, 'depth roots')
    add('depth', (k for r in depth for k in children(chess.Board(r['root']['fen']),
                                                      (it['move'] for it in r['it']))))
    screen = read(BASE/HOLDINGS[3])
    check(len(screen) == 720, 'screen roots')
    add('screen', (k for r in screen for k in screen_keys(r)))
    phase = read(BASE/HOLDINGS[4])['cases']
    check(len(phase) == 720, 'phase cases')
    add('phase', (fen(r['fen']) for case in phase for r in case['picks']))
    trace = read(BASE/HOLDINGS[5])
    check(len(trace) == 48, 'frontier traces')
    add('frontier', [fen(r['root']['fen']) for r in trace] +
        [fen(f) for r in trace for pair in r['pairs']
         for f in [pair['fen'], *(c['fen'] for c in pair['children'])]])
    for name, path, n in zip(('fast', 'clock', 'confirmation', 'transfer', 'independent'), HOLDINGS[6:],
                              (960,240,480,900,independent_count()), strict=True):
        rec = read(BASE/path)
        check(len(rec['audit']) == n, 'opening count')
        add(name, [fen(f) for f in rec['excluded']] + [fen(r['fen']) for r in rec['audit']])
    fen.cache_clear()
    return groups

def contains(sorted_keys, query):
    """Exact uint64 lookup, shape-preserving, no sentinel assumptions."""
    if not len(sorted_keys):
        return np.zeros(query.shape, dtype=bool)
    idx = np.searchsorted(sorted_keys, query)
    return sorted_keys[np.minimum(idx, len(sorted_keys)-1)] == query

def sieve(probes, bits=24):
    """One-sided low-bit filter, followed by exact membership."""
    mask = np.uint64((1<<bits)-1)
    prefilter = np.zeros(int(mask)+1, bool)
    prefilter[probes & mask] = True
    def intersect(other):
        possible = other[prefilter[other & mask]]
        return possible[contains(probes, possible)]
    return intersect

def key_index():
    """Verify each .keys digest is tied to its original manifest training shard."""
    parts = []
    for r in read(SCALE/'manifest.json')['train']:
        name = Path(r['file']).stem
        entry = read(SCALE/(name+'.json'))
        check(entry['rec'] == r and entry['block']['source'] == r['sha256'], 'key provenance')
        parts.append(dict(path=name+'.keys', sha256=entry['keys'], rows=r['count']))
    check(sum(x['rows'] for x in parts) == 811597824, 'legacy rows')
    return parts

def previous(keys, dest, parts, pause):
    """Scan original .keys one file at a time, with resumable 12-shard checkpoints."""
    probes = np.unique(keys)
    check(len(probes) > 0, 'empty holdout')
    hit = sieve(probes)
    tag = digest(probes.tobytes())
    dest.mkdir(exist_ok=True)
    matches, batches = [], {}
    for i in range(0, len(parts), 12):
        pause()
        path = dest / f'{i:03d}.json'
        ids = parts[i:i+12]
        if path.exists():
            rec = read(path)
            check(rec['probes'] == tag and rec['parts'] == ids, 'prior resume inputs')
            check(rec['digest'] == digest(np.array(rec['keys'], '<u8').tobytes()), 'prior resume data')
        else:
            found = []
            for src in ids:
                pause()
                data = np.fromfile(SCALE/src['path'], '<u8')
                check(len(data) == src['rows'] and digest(data) == src['sha256'], src['path'])
                found.extend(hit(data).tolist())
                del data
            rec = dict(probes=tag, parts=ids, keys=found,
                       digest=digest(np.array(found, '<u8').tobytes()))
            save(path, rec)
        batches[path.name] = sha(path)
        matches.extend(rec['keys'])
    full = np.unique(np.asarray(matches, '<u8'))
    check(contains(probes, full).all(), 'prior match list')
    return full, dict(rows=sum(x['rows'] for x in parts), unique_holdout_hits=len(full),
                      batches=batches, probe_sha256=tag)

def accepted(keys, blocked, groups):
    """First occurrence by source frame then line, including cross-role duplicates."""
    ineligible = contains(blocked, keys)
    flag = ineligible.any(1)
    overlaps = {}
    if flag.any():
        hits = keys[flag]
        for name, items in groups.items():
            mask = contains(items, hits)
            if mask.any():
                overlaps[name] = dict(rows=int(mask.any(1).sum()),
                                      parent=int(mask[:,0].sum()), children=int(mask[:,1:].sum()),
                                      keys=[int(k) for k in np.unique(hits[mask])])
    # Reserve every eligible board once. Even if a peer is dropped because a different
    # board appeared previously, never reuse its boards. This is conservative.
    ids = np.flatnonzero(~flag)
    unique, idx = np.unique(keys[ids].reshape(-1), return_index=True)
    first = np.zeros(3*len(ids), bool)
    first[idx] = True
    keep = ids[first.reshape(-1,3).all(1)]
    counts = dict(candidates=len(keys), excluded=int(flag.sum()), by_source=overlaps,
                  repeated=len(ids)-len(keep), retained=len(keep))
    check(counts['excluded'] + counts['repeated'] + counts['retained'] == len(keys), 'accounting')
    return keep, counts
