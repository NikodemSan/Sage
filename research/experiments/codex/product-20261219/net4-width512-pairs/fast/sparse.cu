// WIDTH is set by the Python compiler wrapper. One vector holds four floats.
// Inputs use a contiguous pad suffix. Match PyTorch's four FP32 partial sums.
extern "C" __global__ void read_rows(const long long* __restrict__ ids,
    const float* __restrict__ table,float* out){
    int row=blockIdx.x, k=threadIdx.x;
    float sums[4]={};
    #pragma unroll
    for(int i=0;i<32;++i){
        unsigned int id=ids[row*32+i];
        if(id<6144) sums[i%4]+=table[id*WIDTH+k];
    }
    out[row*WIDTH+k]=sums[0]+sums[1]+sums[2]+sums[3];
}
extern "C" __global__ void add_rows(const long long* __restrict__ ids,
    const float* __restrict__ grad,float* dw){
    int row=blockIdx.x, k=threadIdx.x;
    float x=grad[row*WIDTH+k];
    #pragma unroll
    for(int i=0;i<32;++i){
        unsigned int id=ids[row*32+i];
        if(id<6144)atomicAdd(dw+id*WIDTH+k,x);
    }
}

// One warp per position. Use signed floor division for the tapered baseline.
extern "C" __global__ void unpack(const short* __restrict__ x, const int* __restrict__ tbl,
    long long* idx, float* base, long long* buckets){
    int r=blockIdx.x*8+threadIdx.x/32, i=threadIdx.x%32;
    const short* p=x+36*r;
    int a=p[i],wk=p[34]&255,bk=(p[34]>>8)^56, stm=p[35]&1;
    int wt=(wk/16*2+wk%8/4)*768+a;
    int bt=(bk/16*2+bk%8/4)*768+((a+384)%768^56);
    idx[32*(r+stm*16384)+i]=a==768?6144:wt;
    idx[32*(r+(1-stm)*16384)+i]=a==768?6144:bt;
    int m=tbl[a],e=tbl[769+a],phase=tbl[1538+(a>>6)],count=(a!=768);
    #pragma unroll
    for(int j=16;j>0;j/=2){
        m+=__shfl_down_sync(0xffffffff,m,j);
        e+=__shfl_down_sync(0xffffffff,e,j);
        phase+=__shfl_down_sync(0xffffffff,phase,j);
        count+=__shfl_down_sync(0xffffffff,count,j);
    }
    if(i==0){
        phase=min(24,phase);
        int q=m*phase+e*(24-phase);
        base[r]=(stm?-1:1)*((q-(q<0?23:0))/24);
        buckets[r]=(count-2)/4;
    }
}
extern "C" __global__ void head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,float* products){
    int r=blockIdx.x,k=threadIdx.x;
    int c=k+WIDTH*(r/16384), i=r%16384;
    float s=fminf(1.f,fmaxf(0.f,acc[r*WIDTH+k]+bias[k]));
    products[i*(2*WIDTH)+c]=s*s*weights[buckets[i]*(2*WIDTH)+c];
}
// Gradient for one column across 32 positions. Keep head reductions local.
extern "C" __global__ void reverse_head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,const float* grad,float* grad_acc,float* partial){
    int tile=blockIdx.x/2,side=blockIdx.x%2,k=threadIdx.x,c=k+side*WIDTH;
    float sums[8]={};
    #pragma unroll 4
    for(int j=0;j<32;j++){
        int i=tile*32+j,p=(i+16384*side)*WIDTH+k;
        int h=buckets[i];
        float z=acc[p]+bias[k],s=fminf(1.f,fmaxf(0.f,z)),g=grad[i];
        grad_acc[p]=(z>=0.f && z<=1.f)?(g*weights[h*(2*WIDTH)+c])*(s+s):0.f;
        float dw=g*(s*s);
        #pragma unroll
        for(int n=0;n<8;n++)if(h==n)sums[n]+=dw;
    }
    #pragma unroll
    for(int n=0;n<8;n++)partial[(tile*8+n)*(2*WIDTH)+c]=sums[n];
}

extern "C" __global__ void read_four(const long long* __restrict__ ids,
    const float4* __restrict__ table,float4* out){
    int row=blockIdx.x*2+threadIdx.x/(WIDTH/4), k=threadIdx.x%(WIDTH/4);
    float4 sums[4]={};
    #pragma unroll 4
    for(int i=0;i<32;++i){
        unsigned int id=ids[row*32+i];
        if(id>=6144)break;
        float4 v=table[id*(WIDTH/4)+k];
        sums[i%4].x+=v.x; sums[i%4].y+=v.y; sums[i%4].z+=v.z; sums[i%4].w+=v.w;
    }
    float4 r=sums[0];
    #pragma unroll
    for(int j=1;j<4;j++){
        r.x+=sums[j].x; r.y+=sums[j].y; r.z+=sums[j].z; r.w+=sums[j].w;
    }
    out[row*(WIDTH/4)+k]=r;
}
extern "C" __global__ void skip_zero(const long long* __restrict__ ids,
    const float* __restrict__ grad,float* dw){
    int row=blockIdx.x, k=threadIdx.x;
    float x=grad[row*WIDTH+k];
    if(x==0.f)return;
    #pragma unroll 4
    for(int i=0;i<32;++i){
        unsigned int id=ids[row*32+i];
        if(id>=6144)break;
        atomicAdd(dw+id*WIDTH+k,x);
    }
}
extern "C" __global__ void read_short(const long long* __restrict__ ids,
    const float* __restrict__ table,float* out){
    int row=blockIdx.x, k=threadIdx.x;
    float sums[4]={};
    #pragma unroll 4
    for(int i=0;i<32;++i){
        unsigned int id=ids[row*32+i];
        if(id>=6144)break;
        sums[i%4]+=table[id*WIDTH+k];
    }
    out[row*WIDTH+k]=sums[0]+sums[1]+sums[2]+sums[3];
}


// One warp per perspective. Compact legal pawn pairs in canonical traversal
// order. Each pawn contributes one row for each earlier pawn within a file.
// 16 pawns have at most C(16,2)=120 rows. Slot 127 holds the count.
extern "C" __global__ void pair_ids(const long long* __restrict__ ids,
    const short* __restrict__ lut,short* __restrict__ out){
    int r=blockIdx.x*8+(threadIdx.x>>5),i=threadIdx.x&31;
    int id=ids[32*r+i],a=id%768,sq=a%64,p=a/64;
    bool pawn=id<6144&&(p==0||p==6);
    unsigned active=__ballot_sync(0xffffffffu,pawn);
    unsigned invalid=__ballot_sync(0xffffffffu,pawn&&(sq<8||sq>=56));
    int np=__popc(active);
    short* dest=out+128*r;
    if(np>16||invalid){if(!i)dest[127]=-1;return;}
    const unsigned lower=(1u<<i)-1;
    // Compress input pawn IDs by warp ballots. Only the first np lanes are live.
    __shared__ short list[8][16];
    short* q=list[threadIdx.x>>5];
    if(pawn)q[__popc(lower&active)]=(p?48:0)+sq-8;
    __syncwarp();
    int my=i<np?q[i]:0;
    int n=0;
    for(int j=1;j<np;j++){
        int other=__shfl_sync(0xffffffffu,my,j);
        int k=i<j?lut[97*my+other]:-1;
        unsigned sel=__ballot_sync(0xffffffffu,k>=0);
        if(k>=0)dest[n+__popc(lower&sel)]=k;
        n+=__popc(sel);
    }
    if(i==0)dest[127]=n;
}

extern "C" __global__ void pair_forward(const short* __restrict__ ix,
    const float* __restrict__ pw,float* __restrict__ acc){
    int r=blockIdx.x,k=threadIdx.x;
    const short* p=ix+128*r;
    int n=p[127];
    float sum=0.f;
    #pragma unroll 4
    for(int j=0;j<n;j++)sum+=pw[256*p[j]+k];
    acc[WIDTH*r+k]+=n<0?__int_as_float(0x7fc00000):sum;
}
extern "C" __global__ void pair_backward(const short* __restrict__ ix,
    const float* __restrict__ grad,float* __restrict__ dp){
    int r=blockIdx.x,k=threadIdx.x;
    float g=grad[WIDTH*r+k];
    if(!g)return;
    const short* p=ix+128*r;
    int n=p[127];
    #pragma unroll 4
    for(int j=0;j<n;j++)atomicAdd(dp+256*p[j]+k,g);
}
