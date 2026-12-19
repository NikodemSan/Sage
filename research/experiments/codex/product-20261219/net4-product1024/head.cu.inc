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

