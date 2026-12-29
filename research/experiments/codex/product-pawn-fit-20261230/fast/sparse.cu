// WIDTH is set by the Python compiler wrapper. One vector holds four floats.
// Inputs use a contiguous pad suffix. Match PyTorch's four FP32 partial sums.
extern "C" __global__ void add_rows(const long long* __restrict__ ids,
    const float* __restrict__ grad,float* dw){
    int row=blockIdx.x, k=threadIdx.x;
    float x=grad[row*WIDTH+k];
    #pragma unroll
    for(int i=0;i<32;++i){
        unsigned int id=ids[row*32+i];
        if(id<18432)atomicAdd(dw+id*WIDTH+k,x);
    }
}

// Expand labels for both perspectives in one warp per board. Mark illegal rows
// non-finite rather than silently aliasing an index in an adjacent piece type.
__device__ __forceinline__ int tagged(int code,int own,int other) {
    return 192*(code>>6)+(code&63)+(own ? (other?144:48) : (other?112:0));
}
extern "C" __global__ void unpack(const short* __restrict__ x,const int* __restrict__ tbl,
    long long* idx,float* base,long long* buckets) {
    int r=blockIdx.x*8+threadIdx.x/32, i=threadIdx.x%32;
    const short* p=x+36*r;
    int a=p[i],wk=p[34]&255,bk=(p[34]>>8)^56,stm=p[35]&1;
    int sq=a&63, typ=a>>6;
    int bad=a<0 || a>768 || ((typ==0 || typ==6) && (sq<8 || sq>=56));
    int invalid=__any_sync(0xffffffff,bad);
    if (invalid){
        a=768;
        typ=12;
    }
    typedef unsigned long long U64;
    U64 bit=1ULL<<sq;
    U64 w=(typ==0)?bit:0, b=(typ==6)?bit:0;
    #pragma unroll
    for(int j=16;j>0;j/=2){
        w|=__shfl_xor_sync(0xffffffff,w,j);
        b|=__shfl_xor_sync(0xffffffff,b,j);
    }
    const U64 left=0xfefefefefefefefeULL, right=0x7f7f7f7f7f7f7f7fULL;
    int wc=((((w&left)<<7)|((w&right)<<9))&bit)!=0;
    int bc=((((b&left)>>9)|((b&right)>>7))&bit)!=0;
    int wt=(wk/16*2+wk%8/4)*768+a;
    int bt=(bk/16*2+bk%8/4)*768+(((a+384)%768)^56);
    idx[32*(r+stm*16384)+i]=a==768?18432:tagged(wt,wc,bc);
    idx[32*(r+(1-stm)*16384)+i]=a==768?18432:tagged(bt,bc,wc);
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
        base[r]=invalid?__int_as_float(0x7fc00000):(float)((stm?-1:1)*((q-(q<0?23:0))/24));
        buckets[r]=invalid?0:(count-2)/4;
    }
}

// At most one read per piece in the sparse pass. The first 64 slots are
// shared with T13. The other 128 combine one T13 row with a context term.
extern "C" __global__ void fold(const float* __restrict__ w,const float* __restrict__ c,float* out){
    int r=blockIdx.x,k=threadIdx.x;
    int slot=r%192;
    int sq=slot-(slot<64?0:slot<112?48:slot<160?112:144);
    float v=w[(r/192*64+sq)*WIDTH+k];
    if(slot>=64)v+=.5f*c[(r/192%12*128+slot-64)*WIDTH+k];
    out[r*WIDTH+k]=v;
}
extern "C" __global__ void unfold(const float* __restrict__ grad,float* dw,float* dc){
    int r=blockIdx.x,k=threadIdx.x;
    if(r<6144){
        int sq=r%64;
        const float* g=grad+(r/64*192+sq)*WIDTH+k;
        float v=g[0];
        if(sq>=16)v+=g[48*WIDTH];
        if(sq<48)v+=g[112*WIDTH];
        if(sq>=16 && sq<48)v+=g[144*WIDTH];
        dw[r*WIDTH+k]=v;
    }else{
        r-=6144;
        const float* g=grad+(r/128*192+64+r%128)*WIDTH+k;
        float v=0.f;
        #pragma unroll
        for(int j=0;j<8;++j)v+=g[j*2304*WIDTH];
        dc[r*WIDTH+k]=.5f*v;
    }
}
// One column per lane, one row per position and perspective. The final
// WIDTH-512 terms gate correspondingly placed leading channels.
extern "C" __global__ void head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,float* products){
    int r=blockIdx.x,k=threadIdx.x;
    int c=k+512*(r/16384), i=r%16384;
    int p=r*WIDTH+k;
    float a=fminf(1.f,fmaxf(0.f,acc[p]+bias[k]));
    float b=k<WIDTH-512?fminf(1.f,fmaxf(0.f,acc[p+512]+bias[k+512])):a;
    products[i*1024+c]=(a*b)*weights[buckets[i]*1024+c];
}
extern "C" __global__ void reverse_head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,const float* grad,float* grad_acc,float* partial){
    int tile=blockIdx.x/2, side=blockIdx.x%2, k=threadIdx.x, c=k+side*512;
    float sums[8]={};
    #pragma unroll 4
    for(int j=0;j<32;j++){
        int i=tile*32+j, p=(i+16384*side)*WIDTH+k;
        int h=buckets[i];
        float z=acc[p]+bias[k], a=fminf(1.f,fmaxf(0.f,z)),g=grad[i], gw=g*weights[h*1024+c];
        float b=a;
        if(k<WIDTH-512){
            float u=acc[p+512]+bias[k+512];
            b=fminf(1.f,fmaxf(0.f,u));
            grad_acc[p]=(z>=0.f && z<=1.f)?gw*b:0.f;
            grad_acc[p+512]=(u>=0.f && u<=1.f)?gw*a:0.f;
        }else{
            grad_acc[p]=(z>=0.f && z<=1.f)?gw*(a+a):0.f;
        }
        float dw=g*(a*b);
        #pragma unroll
        for(int n=0;n<8;n++)if(h==n)sums[n]+=dw;
    }
    #pragma unroll
    for(int n=0;n<8;n++)partial[(tile*8+n)*1024+c]=sums[n];
}


extern "C" __global__ void read_four(const long long* __restrict__ ids,
    const float4* __restrict__ table,float4* out){
    int row=blockIdx.x*2+threadIdx.x/(WIDTH/4), k=threadIdx.x%(WIDTH/4);
    float4 sums[4]={};
    #pragma unroll 4
    for(int i=0;i<32;++i){
        unsigned int id=ids[row*32+i];
        if(id>=18432)break;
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
