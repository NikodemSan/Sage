"""Independent reconstruction of the full probe before its first score."""
import sys,random,collections,json
import select_pv as a
from select_pv import np,chess,sha,read,R,D,L,A,p,q
def main():
    assert __debug__ and sys.version_info[:2]==(3,12)
    a.pin(11)
    src=R/'selected.json'
    assert sha(src)=='98a64acad22af18f434f2cda36e3180f5d99b31af49220faa2eafbc2e6fe7c91'
    selected=read(src)
    assert sha(R/'probe.json')==selected['sha'] and sha(R/'lock.json')==selected['parent']
    lock=read(R/'lock.json')
    assert lock['seed']==20122620
    for f,h in lock['files'].items():assert sha(D/f)==h
    block=np.unique(np.concatenate([np.load(A/f).reshape(-1) for f in ['holdout.keys.npy','protected.keys.npy','train.keys.npy']]))
    assert np.array_equal(block,np.load(R/'blocked.npy'))
    items=[]; framefiles=[]
    for i in range(16):
        path=R/f'frame{i:02d}.json'
        assert sha(path)==selected['files'][path.name]
        frame=read(path)
        assert frame['input']==a.LOCK[f'ranges/frame{i}.zst']
        assert len(frame['records'])==192
        assert all(x['frame']==i for x in frame['records'])
        items.extend(frame['records'])
        framefiles.append(frame)
    ids=np.unique(np.array([y for r in items for y in r['keys']],'<u8'))
    summary=selected['corpus']
    d=p.digest(ids.tobytes())
    assert d==summary['probe_sha256'] and not q.contains(block,ids).any()
    parts=q.key_index()
    used=set();past=set()
    assert len(parts)==288 and len(summary['batches'])==24
    assert sum(x['rows'] for x in parts)==summary['rows']==811597824
    for j in range(0,288,12):
        path=R/'prior'/f'{j:03d}.json'
        assert sha(path)==summary['batches'][path.name]
        detail=read(path)
        assert detail['parts']==parts[j:j+12] and detail['probes']==d
        assert detail['digest']==p.digest(np.array(detail['keys'],'<u8').tobytes())
        past.update(detail['keys'])
    assert set(ids.tolist())>=past and len(past)==summary['unique_holdout_hits']
    result=read(R/'probe.json')
    ix=0; tactical_count=0; white_count=0
    for i,frame in enumerate(framefiles):
        raw=(L/f'ranges/frame{i}.zst').read_bytes()
        assert p.digest(raw)==frame['input']
        lines=p.decode(raw).split(b'\n')
        perm=list(range(1,len(lines)-1))
        random.Random(20122620+i).shuffle(perm)
        for j,n in enumerate((2,4,6)):
            by_line={x['line']:x for x in frame['records'] if x['plies']==n}
            order=[v for v in perm[j::3] if v in by_line]
            assert len(by_line)==64 and list(by_line)==order
            size=0
            for source_id in order:
                if size>=32:break
                r=by_line[source_id]
                if past.intersection(r['keys']) or used.intersection(r['keys']):continue
                assert result[ix]==dict(id=ix,**r)
                rec=json.loads(lines[source_id])
                root=chess.Board(rec['fen']+' 0 1')
                assert root.is_valid() and len(root.piece_map())>=21
                assert root.fen(en_passant='fen')==r['fen'] and root.turn is r['white']
                e=sorted((e for e in rec['evals'] if len(e['pvs'])>1),
                    key=lambda x:(-x['depth'],-x['knodes'],-len(x['pvs'])))[0]
                assert e['depth']==r['depth']>=18 and e['knodes']==r['knodes']>=100
                keys=[p.fen_key(r['fen'])]
                assert len(r['lines'])==2
                for label,t in zip(e['pvs'][:2],r['lines'],strict=True):
                    expected=label['line'].split()[:n+1]
                    assert t['moves']+[t['next']]==expected and len(t['moves'])==n
                    assert abs(label['cp'])<=300 and label['cp']==(t['cp'] if root.turn else -t['cp'])
                    b=root.copy()
                    forcing=int(b.is_check())
                    for u in t['moves']:
                        m=chess.Move.from_uci(u)
                        assert m in b.legal_moves
                        forcing+=int(b.is_capture(m) or m.promotion is not None)
                        b.push(m)
                        assert b.is_valid()
                        forcing+=int(b.is_check())
                        keys.append(p.fen_key(b.fen(en_passant='fen')))
                    assert b.fen(en_passant='fen')==t['fen'] and bool(forcing)==t['tactical']
                    assert 21<=len(b.piece_map())<=28 and b.turn==root.turn and not b.is_check()
                    nextmove=chess.Move.from_uci(t['next'])
                    assert nextmove in b.legal_moves and not b.is_capture(nextmove) and not nextmove.promotion
                y,z=r['lines']
                assert y['moves'][0]!=z['moves'][0] and 10<=y['cp']-z['cp']<=180
                assert keys==r['keys'] and len(set(keys))==1+2*n
                used.update(keys)
                tactical_count+=int(y['tactical'] or z['tactical'])
                white_count+=int(root.turn)
                size+=1;ix+=1
            assert size==32
    assert ix==len(result)==selected['count']==1536
    assert len(used)==selected['distinct']==13824 and not (past&used)
    assert not np.any(np.isin(np.array(list(used),dtype='<u8'),block,kind='sort'))
    summary=dict(selected=sha(src),script=sha(R/'verify_pv.py'),probe=sha(R/'probe.json'),
        rows=ix,identities=len(used),previous_rows=811597824,blocked=len(block),tactical=tactical_count,white=white_count,
        unique_pool_hits=len(past),overlaps=0)
    a.write(R/'verified.json',summary)
    print(sha(R/'verified.json'),summary)
if __name__=='__main__':main()
