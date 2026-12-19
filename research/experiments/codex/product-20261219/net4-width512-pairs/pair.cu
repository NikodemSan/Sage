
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
