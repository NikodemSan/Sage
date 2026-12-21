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

