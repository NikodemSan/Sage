def grouped_dot(us,them,values,off):
    """Integer sums in binary64. All intermediate magnitudes are below 2**53."""
    w=values[off:off+2081]
    total=w[2080]*(QA*QA)
    for g in range(16):
        z=w[2048+g]*(QA*QA)
        direct=0.0
        for j in range(32):
            k=g*32+j
            a=min(QA,max(0,us[k]))
            b=min(QA,max(0,them[k]))
            c=min(QA,max(0,us[k+512]))
            d=min(QA,max(0,them[k+512]))
            left=float(a*c)
            right=float(b*d)
            direct+=left*w[k]+right*w[512+k]
            z+=left*w[1024+k]+right*w[1536+k]
        q=(min(QA*QA*QB,max(0,np.int64(z)))+(QA*QB)//2)//(QA*QB)
        total+=direct+float(q*q)*w[2064+g]
    return np.int64(total)

