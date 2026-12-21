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
// Two groups for each perspective. Each lane emits both same-view and
// opposite-view products. The two right factors are shared across views.
extern "C" __global__ void head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,float* products){
    int r=blockIdx.x, k=threadIdx.x, side=r/16384, i=r%16384;
    int p=r*WIDTH+k, q=(r^16384)*WIDTH+k;
    int c=k+side*1024, o=i*2048+c, w=buckets[i]*2048+c;
    float a=fminf(1.f,fmaxf(0.f,acc[p]+bias[k]));
    float b=fminf(1.f,fmaxf(0.f,acc[p+512]+bias[k+512]));
    float d=fminf(1.f,fmaxf(0.f,acc[q+512]+bias[k+512]));
    products[o]=(a*b)*weights[w];
    products[o+512]=(a*d)*weights[w+512];
}
extern "C" __global__ void reverse_head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,const float* grad,float* grad_acc,float* partial){
    int tile=blockIdx.x/2, side=blockIdx.x%2, k=threadIdx.x, c=k+side*1024;
    float sums[8]={}, cross[8]={};
    #pragma unroll 4
    for(int j=0;j<32;j++){
        int i=tile*32+j, p=(i+16384*side)*WIDTH+k, q=(i+16384*(side^1))*WIDTH+k;
        int h=buckets[i], w=h*2048+c;
        float x=acc[p]+bias[k], y=acc[p+512]+bias[k+512];
        float a=fminf(1.f,fmaxf(0.f,x)), b=fminf(1.f,fmaxf(0.f,y));
        float u=fminf(1.f,fmaxf(0.f,acc[q]+bias[k]));
        float d=fminf(1.f,fmaxf(0.f,acc[q+512]+bias[k+512]));
        float g=grad[i], s=g*weights[w], t=g*weights[w+512];
        float other=g*weights[h*2048+1024*(side^1)+k+512];
        // Gather the other view's contribution to the local right factor.
        // The two lanes for the two views write disjoint gradients.
        grad_acc[p]=(x>=0.f && x<=1.f)?s*b+t*d:0.f;
        grad_acc[p+512]=(y>=0.f && y<=1.f)?s*a+other*u:0.f;
        float dw=g*(a*b), dx=g*(a*d);
        #pragma unroll
        for(int n=0;n<8;n++)if(h==n){sums[n]+=dw;cross[n]+=dx;}
    }
    #pragma unroll
    for(int n=0;n<8;n++){
        int o=(tile*8+n)*2048+c;
        partial[o]=sums[n];
        partial[o+512]=cross[n];
    }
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
