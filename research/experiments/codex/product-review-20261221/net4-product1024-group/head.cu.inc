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

