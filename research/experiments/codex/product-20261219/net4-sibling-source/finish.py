"""Assemble, verify and publish the local read-only handoff marker last."""
from collections import Counter
from pathlib import Path

import frames
import policy as d
import quarantine as q
from pairs import check, digest, np, packed_keys, read, save, save_array, sha

def ordered(records, split):
    return [records[i] for i in sorted(records) if records[i]['archive']['task']['split']==split]

def previous(dest, hold, parts, pause):
    _, keys, _ = frames.gather(dest/'frames',hold)
    return q.previous(keys, dest/'prior', parts, pause)

def write_split(dest, split, rows, keys, loc, kept):
    seed = d.SEED + int(split=='holdout')
    rng = np.random.default_rng(seed)
    rng.shuffle(kept)
    meta = save_array(dest/(split+'.npy'), rows[kept])
    meta['keys'] = save_array(dest/(split+'.keys.npy'), keys[kept])
    meta['source'] = save_array(dest/(split+'.source.npy'), loc[kept])
    meta['shuffle_seed'] = seed
    meta['crowded'] = int((rows[kept,0,20] < 768).sum())
    return meta

def assemble(dest, records, groups, previous_matches, prior, pause):
    known = np.unique(np.concatenate(list(groups.values())))
    prot = save_array(dest/'protected.keys.npy', known)
    arrays = {}
    stats = {}
    forbidden = {'known': known}
    for split in ('holdout','train'):
        pause()
        items = ordered(records,split)
        rows, keys, loc = frames.gather(dest/'frames', items)
        if split=='holdout':
            # Reserve all three board identities for every raw holdout candidate,
            # including matches excluded from the final held-out metric.
            forbidden['holdout'] = np.unique(keys)
            extra = {'prior':previous_matches}
        else:
            extra = {'holdout':forbidden['holdout']}
        blocked = np.union1d(known,next(iter(extra.values())))
        kept, stats[split] = q.accepted(keys,blocked,{**groups,**extra})
        check(len(kept)>0 and len(np.unique(loc[kept,0]))==len(items), 'empty frame or split')
        arrays[split] = write_split(dest,split,rows,keys,loc,kept)
        del rows, keys, loc, kept
    save(dest/'overlap.json', stats)
    note = dict(validation=dict(rows=len(groups['validation']),sha256=q.VALID),
                protected=prot, prior=prior, groups={k:len(v) for k,v in groups.items()},
                overlap=sha(dest/'overlap.json'))
    return arrays,note

def load_checked(dest, meta, dtype, shape):
    path = dest/meta['path']
    check(sha(path)==meta['sha256'], path.name+' checksum')
    a = np.load(path, mmap_mode='r', allow_pickle=False)
    check(a.dtype==np.dtype(dtype) and a.shape==(meta['rows'],*shape) and
          a.flags.c_contiguous, path.name+' layout')
    return a

def verify_split(dest, split, meta, records, blocked):
    rows = load_checked(dest,meta,'<i2',(2,36))
    keys = load_checked(dest,meta['keys'],'<u8',(3,))
    loc = load_checked(dest,meta['source'],'<u4',(2,))
    check(len(rows)==len(keys)==len(loc), 'row identity')
    byframe = np.argsort(loc[:,0],kind='stable')
    frame_ids = loc[byframe,0]
    items = ordered(records,split)
    check(set(np.unique(frame_ids))=={x['archive']['task']['i'] for x in items}, 'split provenance')
    for rec in items:
        t = rec['archive']['task']
        i = t['i']
        ids = byframe[np.searchsorted(frame_ids,i):np.searchsorted(frame_ids,i+1)]
        src = frames.paths(dest/'frames',t)[2]
        check(sha(src)==rec['sha256'], 'source frame changed')
        with np.load(src,allow_pickle=False) as a:
            lines = a['lines']
            idx = np.searchsorted(lines,loc[ids,1])
            check(np.array_equal(lines[idx],loc[ids,1]) and
                  np.array_equal(rows[ids],a['rows'][idx]) and
                  np.array_equal(keys[ids],a['keys'][idx]), 'incorrect shuffle or provenance')
    check(len(np.unique(keys))==keys.size, 'duplicate board')
    for start in range(0,len(rows),8192):
        r, k = rows[start:start+8192], keys[start:start+8192]
        x = r.reshape(-1,36)
        pcs = x[:,:32]
        check(np.array_equal(packed_keys(x),k[:,1:].reshape(-1)), 'child key mismatch')
        check(np.all((pcs[:,1:]>pcs[:,:-1]) | (pcs[:,1:]==768)), 'piece order')
        check((pcs[:,6]<768).all(), 'too few pieces')
        for piece, sq in ((5,x[:,34]&255),(11,x[:,34]>>8)):
            check((((pcs//64)==piece).sum(1)==1).all() and (sq>=0).all() and
                  (sq<64).all() and (pcs==(sq+piece*64)[:,None]).any(1).all(), 'king encoding')
        gap = r[:,1,32]-r[:,0,32]
        check((np.abs(x[:,32].astype(np.int32))<=300).all() and
              ((gap>=10)&(gap<=180)).all() and (r[:,0,35]==r[:,1,35]).all() and
              ((x[:,33]==0)|(x[:,33]==1)).all(), 'label orientation or clock')
        check(not q.contains(blocked, k).any(), 'validation leakage')
    return keys

def verify(dest, manifest, records, prior_matches, full=True):
    arrays, exc = manifest['arrays'], manifest['exclusions']
    protected = load_checked(dest,exc['protected'],'<u8',())
    check((protected[1:]>protected[:-1]).all(), 'protected order')
    check(sha(dest/'overlap.json')==exc['overlap'], 'overlap log')
    hold = verify_split(dest,'holdout', arrays['holdout'], records,
                        np.union1d(protected,prior_matches))
    raw_hold = frames.gather(dest/'frames',ordered(records,'holdout'))[1]
    check(q.contains(np.unique(raw_hold),hold).all(), 'holdout identity')
    verify_split(dest,'train',arrays['train'],records,np.union1d(protected,raw_hold.ravel()))
    if full:
        source = manifest['source']
        check(source['frames']==len(records)==d.N and len(ordered(records,'holdout'))==16,
              'sample counts')
        check(source['wire']<=d.MAX_WIRE and len({r['archive']['sha256'] for r in records.values()})
              == len({r['plain'] for r in records.values()}) == d.N, 'source duplicates or byte cap')
        for k,h in manifest['files'].items():
            check(sha(dest/k)==h, 'metadata changed '+k)
        check(read(dest/'sources.json')==[records[i] for i in range(d.N)], 'sources changed')

def manifest(dest, records, arrays, exc):
    save(dest/'sources.json', [records[i] for i in range(d.N)])
    totals = Counter()
    for rec in records.values():
        totals.update(rec['counts'])
    source = dict(**d.SOURCE, frames=len(records), wire=sum(r['archive']['wire'] for r in records.values()),
                  counts=dict(totals), compressed=sum(r['archive']['bytes'] for r in records.values()))
    files = {k:sha(dest/k) for k in ('lock.json','preflight.json','sources.json','overlap.json')}
    return dict(schema=1, complete=True, source=source, files=files, arrays=arrays, exclusions=exc,
                fields='sorted 64*piece+sq, pad 768, raw child STM cp, child halfmove, whiteKing|blackKing<<8, blackSTM',
                order='first child scores 10..180 cp below second in child STM units')
