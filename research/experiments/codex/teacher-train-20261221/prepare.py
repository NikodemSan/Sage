"""Build balanced mixed-training blocks after a complete old-key scan."""
from config import *
from sources import ranges
import numpy as np
from numba import njit
from panel import mix,protected

SIDE=np.array([mix(1234567+i) for i in range(2)],'<u8')
PIECE=np.array([mix(0x987654321+i) for i in range(768)]+[0],'<u8')
SIZE=1<<27


@njit
def check(a):
    for r in a:
        w=0
        b=0
        n=0
        last=-1
        stm=int(r['stm'])
        if stm>1 or r['ply']<12 or not -3000<=r['score']<=3000 or not -1<=r['result']<=1:
            return False
        h=SIDE[stm]
        for t in r['pcs']:
            if t==768:
                last=64
                continue
            if t>767 or (t&63)<=last:
                return False
            last=t&63
            h^=PIECE[t]
            if t//64==5:
                w+=1
                if last!=r['kings'][0]:
                    return False
            if t//64==11:
                b+=1
                if last!=r['kings'][1]:
                    return False
            n+=1
        h=(h^(h>>30))*np.uint64(0xbf58476d1ce4e5b9)
        h=(h^(h>>27))*np.uint64(0x94d049bb133111eb)
        h=h^(h>>31)
        if w!=1 or b!=1 or n<5 or h!=r['key'] or not h:
            return False
    return True


@njit
def add(table,flags,keys,kind):
    mask=len(table)-1
    for x in keys:
        if x==0:
            continue
        j=np.int64(x&np.uint64(mask))
        while table[j] and table[j]!=x:
            j=(j+1)&mask
        table[j]=x
        flags[j]|=kind


@njit
def mark_old(table,flags,keys):
    mask=len(table)-1
    for x in keys:
        j=np.int64(x&np.uint64(mask))
        while table[j]:
            if table[j]==x:
                flags[j]|=2
                break
            j=(j+1)&mask


@njit
def exclude(table,flags,keys):
    mask=len(table)-1
    status=np.empty(len(keys),np.uint8)
    for i,x in enumerate(keys):
        j=np.int64(x&np.uint64(mask))
        while table[j] and table[j]!=x:
            j=(j+1)&mask
        if not x or not table[j]:
            raise ValueError('unknown key')
        status[i]=flags[j]
        flags[j]|=4
    return status


def checks():
    table=np.zeros(32,'<u8')
    flags=np.zeros(32,'u1')
    xs=np.array([3,35,67,31,63,67,99,2**64-1,31],dtype='<u8')
    add(table,flags,xs,0)
    add(table,flags,xs[:2],1)
    mark_old(table,flags,np.array([35,63,99,131],dtype='<u8'))
    assert exclude(table,flags,xs).tolist()==[1,3,0,0,2,4,2,0,4]
    assert (exclude(table,flags,xs)&4).all()


def accepted(rec):
    p=AREA/rec['spec']['id']/'accepted.bin'
    buf=p.read_bytes()
    assert hashlib.sha256(buf).hexdigest()==rec['accepted.bin']
    a=np.frombuffer(buf,dtype=binary_format())
    assert len(a)==rec['counts'][1] and 0<len(a)<=CAP
    return a


def prepare(recs):
    table=np.zeros(SIZE,'<u8')
    flags=np.zeros(SIZE,'u1')
    ban=protected()|set(read(A/'private/quarantine.json'))
    ban.discard(0)
    blocked=np.array(sorted(ban),dtype='<u8')
    assert len(blocked)+len(recs)*CAP<SIZE*.55
    add(table,flags,blocked,1)
    np.save(AREA/'blocked.npy',blocked,allow_pickle=False)
    xs=[]
    for rec in recs:
        a=accepted(rec)
        assert check(a),rec['spec']['id']
        keys=a['key'].copy()
        add(table,flags,keys,0)
        xs.append(keys)
    del a
    print('Validated rows and key encodings',sum(map(len,xs)),flush=True)
    parts=read(A/'legacy_keys.json')
    assert len(parts)==288 and sum(x['count'] for x in parts)==811597824
    for r in parts:
        buf=(OLD/'data'/r['file']).read_bytes()
        assert hashlib.sha256(buf).hexdigest()==r['keys']
        keys=np.frombuffer(buf,'<u8')
        assert len(keys)==r['count'] and keys.min()>0
        mark_old(table,flags,keys)
    print('Old training overlap scanned',flush=True)
    take=[]
    notes=[]
    for rec,keys in zip(recs,xs,strict=True):
        label=rec['spec']['id']
        mask=exclude(table,flags,keys)
        eligible=np.flatnonzero(mask==0).astype('<u4')
        np.random.Generator(np.random.PCG64(SEED+rec['spec']['i'])).shuffle(eligible)
        take.append(eligible)
        notes.append(dict(frame=label,source=rec['spec']['source'],count=len(keys),eligible=len(eligible),
                          protected=int(np.count_nonzero(mask&1)),old=int(np.count_nonzero(mask&2)),
                          duplicate=int(np.count_nonzero(mask&4)),selected=min(QUOTA,len(eligible))))
    del xs,table,flags
    for j,n in enumerate(notes):
        need=QUOTA-min(QUOTA,n['eligible'])
        if need:
            for m in notes[j+1:]+notes[:j]:
                if m['source']==n['source']:
                    extra=min(need,m['eligible']-m['selected'])
                    m['selected']+=extra
                    need-=extra
            assert need==0,'Insufficient same-file rows'
    for j,(n,ix) in enumerate(zip(notes,take,strict=True)):
        p=AREA/n['frame']/'indices.npy'
        np.save(p,ix[:n['selected']],allow_pickle=False)
        n['indices']=sha(p)
    out=dict(source=sha(R/'acquired.json'),code=sha(R/'prepare.py'),old=sha(A/'legacy_keys.json'),
             blocked=sha(AREA/'blocked.npy'),blocked_count=len(blocked),records=notes)
    put(R/'selection.json',out)
    return out


def save(recs,selection):
    groups={}
    for arm in ARMS:
        g=0
        offset=0
        out=np.empty((GROUP*REPLAY,36),'<i2')
        groups[arm]=[]
        for rec,n in zip(recs,selection['records'],strict=True):
            if rec['spec']['arm']!=arm:
                continue
            assert rec['spec']['id']==n['frame']
            ix=np.load(checked(AREA/n['frame']/'indices.npy',n['indices']),allow_pickle=False)
            arr=accepted(rec)
            assert len(ix)==n['selected'] and np.max(ix)<len(arr)
            z=arr.view('<i2').reshape(-1,40)[ix,4:]
            assert np.array_equal(z[:,35]>>8,arr['result'][ix])
            assert np.array_equal(z[:,32],arr['score'][ix])
            begin=0
            while begin<len(z):
                count=min(len(out)-offset,len(z)-begin)
                out[offset:offset+count]=z[begin:begin+count]
                begin+=count
                offset+=count
                if offset==len(out):
                    p=AREA/f'{arm}-g{g}.bin'
                    out.tofile(p)
                    pcs=np.count_nonzero(out[:,:32]!=768,axis=1)
                    result=out[:,35]>>8
                    groups[arm].append(dict(file=p.name,sha256=sha(p),count=len(out),
                        material=np.bincount(pcs,minlength=33).tolist(),ldw=np.bincount(result+1,minlength=3).tolist(),
                        black=int((out[:,35]&1).sum()),mean_result_score=float(np.mean(result*out[:,32])),
                        mid_close=int(np.sum((pcs>=21)&(pcs<=28)&(np.abs(out[:,32])*SCALE[arm]<=100)))))
                    assert groups[arm][-1]['mean_result_score']>0
                    offset=0
                    g+=1
        assert g==3 and offset==0 and sum(v['count'] for v in groups[arm])==COUNT
        print('Packed',arm,COUNT,flush=True)
    put(R/'training.json',dict(selection=sha(R/'selection.json'),groups=groups,scales=SCALE,seed=SEED))


if __name__=='__main__':
    check_inputs()
    checks()
    recs=read(R/'acquired.json')
    assert [r['spec'] for r in recs]==ranges()
    if (R/'selection.json').exists():
        s=read(R/'selection.json')
        assert s['source']==sha(R/'acquired.json') and s['code']==sha(R/'prepare.py')
    else:
        s=prepare(recs)
    save(recs,s)
