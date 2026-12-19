# Packed per-engine storage. A single search thread owns the scratch area.
def pack(z, observe=False):
    w=np.ascontiguousarray(z['w2'],dtype=np.float64)
    if 'j1' not in z: return w
    n=z['j1'].shape[1]
    assert n in (3,7) and w.shape==(8200,) and z['w1'].shape[1]==512
    stride=1041*n+33
    data=np.zeros(8204+(1032+8*stride)//2,np.float64)
    assert abs(w).max()<=16000
    data[:8200]=w
    for b in range(8):data[b*1025:b*1025+256].view(np.int16)[:]=w[b*1025:b*1025+1024]
    data[8200]=n
    data[8203]=int(observe)
    table=data.view(np.float32)[17440:].reshape(8,stride)
    offset=0
    for name,shape in [('j1',(n,1024)),('jb1',(n,)),('j2',(16,n)),('jb2',(16,)),('j3',(16,)),('jb3',())]:
        v=z[name]
        assert v.shape==(8,)+shape and np.isfinite(v).all()
        if name=='j2': v=v.transpose(0,2,1)
        v=v.reshape(8,-1)
        table[:,offset:offset+v.shape[1]]=v/(QA*QA) if name=='j1' else v
        offset+=v.shape[1]
    assert offset==stride
    return data

@fixed((int32[::1],int32[::1],float64[::1],int64),fastmath=True)
def joint_total(us,them,w,bucket):
    a=w.view(np.float32)
    n=int(w[8200])
    off=1025*bucket
    p=17440+bucket*(1041*n+33)
    mat=a[p:p+n*1024]
    dw=w[off:off+256].view(np.int16)
    x=a[16408:17432]
    y=a[17432:17440]
    direct=np.int64(0)
    for i in range(512):
        u=min(np.int32(QA),max(np.int32(0),us[i]))
        v=min(np.int32(QA),max(np.int32(0),them[i]))
        u2=np.int32(u*u)
        v2=np.int32(v*v)
        x[i]=u2
        x[i+512]=v2
        direct+=np.int32(np.int32(u2*dw[i])+np.int32(v2*dw[i+512]))
    for i in range(n):
        s=np.float32(0)
        for k in range(1024):
            s+=mat[1024*i+k]*x[k]
        y[i]=min(np.float32(1),max(np.float32(0),s+a[p+1024*n+i]))
    p+=1025*n
    out=a[p+16*n+32]
    checksum=np.float32(0)
    tail=a[p:p+16*n+33]
    if n==3:
        for i in range(16):
            s=tail[48+i]+y[0]*tail[i]+y[1]*tail[16+i]+y[2]*tail[32+i]
            val=min(np.float32(1),max(np.float32(0),s))
            checksum+=val
            out+=tail[64+i]*val
    else:
        for i in range(16):
            s=tail[112+i]+y[0]*tail[i]+y[1]*tail[16+i]+y[2]*tail[32+i]+y[3]*tail[48+i]+y[4]*tail[64+i]+y[5]*tail[80+i]+y[6]*tail[96+i]
            val=min(np.float32(1),max(np.float32(0),s))
            checksum+=val
            out+=tail[128+i]*val
    if w[8203]!=0:
        w[8201]+=1
        w[8202]+=checksum
    return np.int64(direct)+np.int64(np.rint(float(out)*(QA*QA*QB)))

