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
// One 512-thread block per position. One warp projects 32 products from each view.
// Keep the large direct reduction in the original PyTorch summation order.
template<bool QAT>
__device__ void forward_group(const float* acc, const float* b, const float* w,
                              const long long* bucket, float* out, float* extra,
                              float* act, float* live){
    int i=blockIdx.x, k=threadIdx.x, g=k>>5;
    int p=i*1024+k, q=p+16384*1024, t=bucket[i]*2080;
    float a=fminf(1.f,fmaxf(0.f,acc[p]+b[k]));
    float c=fminf(1.f,fmaxf(0.f,acc[p+512]+b[k+512]));
    float d=fminf(1.f,fmaxf(0.f,acc[q]+b[k]));
    float e=fminf(1.f,fmaxf(0.f,acc[q+512]+b[k+512]));
    float left=a*c, right=d*e;
    out[p]=left*w[t+k];
    out[p+512]=right*w[t+k+512];
    float z=left*w[t+k+1024]+right*w[t+k+1536];
    #pragma unroll
    for(int s=16;s>=1;s>>=1)z+=__shfl_down_sync(0xffffffffu,z,s);
    if((k&31)==0){
        z+=w[t+2048+g];
        float h=fminf(1.f,fmaxf(0.f,z));
        if(QAT)h=floorf(h*255.f+0.5f)*(1.f/255.f);
        int j=i*16+g;
        act[j]=h;
        live[j]=(z>=0.f&&z<=1.f)?1.f:0.f;
        extra[j]=(h*h)*w[t+2064+g];
    }
}
extern "C" __global__ void head(const float* acc, const float* b, const float* w,
                              const long long* bucket, float* out, float* extra,
                              float* act, float* live){
    forward_group<false>(acc,b,w,bucket,out,extra,act,live);
}
extern "C" __global__ void quant_head(const float* acc, const float* b, const float* w,
                              const long long* bucket, float* out, float* extra,
                              float* act, float* live){
    forward_group<true>(acc,b,w,bucket,out,extra,act,live);
}
// Compute the small-unit derivatives once, then reuse in both product views.
// Columns 2048 to 2079 of the same partials hold bias and output derivatives.
extern "C" __global__ void gate_grad(const float* w,const long long* bucket,const float* grad,
                          const float* act,const float* live,float* dg,float* partial){
    int tile=blockIdx.x, k=threadIdx.x, g=k&15;
    float sum[8]={};
    #pragma unroll 4
    for(int j=0;j<32;j++){
        int i=tile*32+j, b=bucket[i], p=i*16+g;
        float x=act[p];
        float v;
        if(k<16){
            float t=(grad[i]*w[b*2080+2064+g])*x;
            v=(t+t)*live[p];
            dg[p]=v;
        }else{
            v=grad[i]*(x*x);
        }
        #pragma unroll
        for(int n=0;n<8;n++)if(n==b)sum[n]+=v;
    }
    #pragma unroll
    for(int n=0;n<8;n++)partial[(tile*8+n)*2080+2048+k]=sum[n];
}
extern "C" __global__ void reverse_head(const float* acc, const float* bias, const float* weights,
                    const long long* buckets, const float* grad,const float* dg,
                    float* grad_acc, float* partial){
    int tile=blockIdx.x/2, side=blockIdx.x%2, k=threadIdx.x, c=k+side*512;
    float direct[8]={}, proj[8]={};
    #pragma unroll 4
    for(int j=0;j<32;j++){
        int i=tile*32+j, p=(i+16384*side)*WIDTH+k;
        int h=buckets[i], wi=h*2080+c;
        float z=acc[p]+bias[k], u=acc[p+512]+bias[k+512];
        float a=fminf(1.f,fmaxf(0.f,z)), b=fminf(1.f,fmaxf(0.f,u));
        float g=grad[i], r=dg[i*16+(k>>5)];
        float gw=g*weights[wi]+r*weights[wi+1024];
        grad_acc[p]=(z>=0.f && z<=1.f)?gw*b:0.f;
        grad_acc[p+512]=(u>=0.f && u<=1.f)?gw*a:0.f;
        float x=a*b;
        #pragma unroll
        for(int n=0;n<8;n++)if(h==n){
            direct[n]+=g*x;
            proj[n]+=r*x;
        }
    }
    #pragma unroll
    for(int n=0;n<8;n++){
        int ix=(tile*8+n)*2080+c;
        partial[ix]=direct[n];
        partial[ix+1024]=proj[n];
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
