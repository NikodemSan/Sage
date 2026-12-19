extern "C" __global__ void add_rows(const long long* __restrict__ ids,
    const float* __restrict__ grad,float* dw){
    int row=blockIdx.x/4, k=threadIdx.x+512*(blockIdx.x%4);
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
// One column per lane, one row per position and perspective. The final
// WIDTH-1024 terms gate correspondingly placed leading channels.
extern "C" __global__ void head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,float* products){
    int r=blockIdx.x/2,k=threadIdx.x+512*(blockIdx.x%2);
    int c=k+1024*(r/16384), i=r%16384;
    int p=r*WIDTH+k;
    float a=fminf(1.f,fmaxf(0.f,acc[p]+bias[k]));
    float b=k<WIDTH-1024?fminf(1.f,fmaxf(0.f,acc[p+1024]+bias[k+1024])):a;
    products[i*2048+c]=(a*b)*weights[buckets[i]*2048+c];
}
extern "C" __global__ void reverse_head(const float* acc,const float* bias,const float* weights,
    const long long* buckets,const float* grad,float* grad_acc,float* partial){
    int tile=blockIdx.x/4, side=(blockIdx.x/2)%2, k=threadIdx.x+512*(blockIdx.x%2), c=k+side*1024;
    float sums[8]={};
    #pragma unroll 4
    for(int j=0;j<32;j++){
        int i=tile*32+j, p=(i+16384*side)*WIDTH+k;
        int h=buckets[i];
        float z=acc[p]+bias[k], a=fminf(1.f,fmaxf(0.f,z)),g=grad[i], gw=g*weights[h*2048+c];
        float b=a;
        if(k<WIDTH-1024){
            float u=acc[p+1024]+bias[k+1024];
            b=fminf(1.f,fmaxf(0.f,u));
            grad_acc[p]=(z>=0.f && z<=1.f)?gw*b:0.f;
            grad_acc[p+1024]=(u>=0.f && u<=1.f)?gw*a:0.f;
        }else{
            grad_acc[p]=(z>=0.f && z<=1.f)?gw*(a+a):0.f;
        }
        float dw=g*(a*b);
        #pragma unroll
        for(int n=0;n<8;n++)if(h==n)sums[n]+=dw;
    }
    #pragma unroll
    for(int n=0;n<8;n++)partial[(tile*8+n)*2048+c]=sums[n];
}


extern "C" __global__ void read_four(const long long* __restrict__ ids,
    const float4* __restrict__ table,float4* out){
    int row=blockIdx.x, k=threadIdx.x;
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
