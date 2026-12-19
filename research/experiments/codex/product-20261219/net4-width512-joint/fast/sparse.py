"""GTX 1660 feature sums. Uses PyTorch's CUDA runtime compiler on the active stream."""
import ctypes as c
from pathlib import Path
import torch
from functools import lru_cache
P=c.c_void_p
ref=c.byref
def ok(code):
    if code:raise RuntimeError('CUDA/RTC error '+str(code))
@lru_cache(None)
def kernels():
    assert torch.cuda.get_device_capability()==(7,5)
    nv=c.WinDLL(str(Path(torch.__file__).parent/'lib/nvrtc64_120_0.dll'))
    driver=c.WinDLL('nvcuda.dll')
    src=b'#define WIDTH 512\n'+Path(__file__).with_suffix('.cu').read_bytes()
    prog=P()
    ok(nv.nvrtcCreateProgram(ref(prog),src,b'sparse.cu',0,None,None))
    opts=(c.c_char_p*2)(b'-arch=sm_75',b'--fmad=false')
    try:
        code=nv.nvrtcCompileProgram(prog,len(opts),opts)
        size=c.c_size_t()
        if code:
            ok(nv.nvrtcGetProgramLogSize(prog,ref(size)))
            log=c.create_string_buffer(size.value)
            ok(nv.nvrtcGetProgramLog(prog,log))
            raise RuntimeError(log.value.decode())
        ok(nv.nvrtcGetCUBINSize(prog,ref(size)))
        data=c.create_string_buffer(size.value)
        ok(nv.nvrtcGetCUBIN(prog,data))
    finally:ok(nv.nvrtcDestroyProgram(ref(prog)))
    module=P()
    ok(driver.cuModuleLoadData(ref(module),data))
    funcs={}
    def run(name,grid,threads,*args):
        if name not in funcs:
            f=P()
            ok(driver.cuModuleGetFunction(ref(f),module,name.encode()))
            funcs[name]=f
        params=[P(x.data_ptr()) for x in args]
        pointers=(P*len(params))(*(c.addressof(x) for x in params))
        ok(driver.cuLaunchKernel(funcs[name],grid,1,1,threads,1,1,0,P(torch.cuda.current_stream().cuda_stream),pointers,None))
    return run

class Sparse(torch.autograd.Function):
    @staticmethod
    def forward(ctx,idx,w):
        assert w.is_cuda and w.is_contiguous() and w.dtype==torch.float32 and w.shape==(6144,512)
        assert idx.device==w.device and idx.is_contiguous() and idx.dtype==torch.long and idx.shape==(32768,32)
        ctx.save_for_backward(idx)
        a=w.new_empty((32768,512))
        kernels()('read_four',16384,256,idx,w,a)
        return a
    @staticmethod
    def backward(ctx,grad):
        idx,=ctx.saved_tensors
        dw=grad.new_zeros((6144,512))
        kernels()('add_rows',32768,512,idx,grad.contiguous(),dw)
        return None,dw

class Squares(torch.autograd.Function):
    @staticmethod
    def forward(ctx,acc,bias):
        assert acc.shape==(32768,512) and bias.shape==(512,)
        assert acc.is_contiguous() and bias.is_contiguous()
        assert acc.dtype==bias.dtype==torch.float32 and acc.is_cuda and bias.is_cuda
        x=acc.new_empty((16384,1024))
        kernels()('squares',32768,512,acc,bias,x)
        ctx.save_for_backward(acc,bias)
        return x
    @staticmethod
    def backward(ctx,grad):
        acc,bias=ctx.saved_tensors
        dx=torch.empty_like(acc)
        kernels()('reverse_squares',32768,512,acc,bias,grad.contiguous(),dx)
        return dx,dx.sum(0)

def model_class(base,method):
    class Net(base):
        def forward(self,first,second,baseline,bucket):
            w,b,v,h=self.w1,self.b1,self.w2,self.b2
            if self.qat:
                from nnue_common import QA,QB
                w,b,v,h=[self._ste(t,q) for t,q in [(w,QA),(b,QA),(v,QB),(h,QB)]]
            idx=torch.cat((first,second))
            if method=='bag':
                table=torch.cat((w,w.new_zeros((1,512))))
                acc=torch.nn.functional.embedding_bag(idx,table,mode='sum',padding_idx=6144)
            elif method=='pads':
                table=torch.cat((w,w.new_zeros((1024,512))))
                pads=6144+torch.arange(len(idx),device=w.device)[:,None]%1024
                acc=table[torch.where(idx==6144,pads,idx)].sum(1)
            else:
                assert method in ('sparse','fused')
                acc=Sparse.apply(idx,w)
            from nnue_common import CP_SCALE
            # Project the 8 small heads together with one FP32 GEMM, then select.
            # Avoid replicating a 1024 x n matrix per training position.
            x=Squares.apply(acc,b)
            mat=torch.cat((v[:,None,:],self.j1),1).reshape(-1,1024)
            bias=torch.cat((h[:,None],self.jb1),1).flatten()
            all_heads=torch.nn.functional.linear(x,mat,bias).view(len(x),8,-1)
            values=all_heads[torch.arange(len(x),device=x.device),bucket]
            u=values[:,1:].clamp(0,1)
            y=(torch.bmm(self.j2[bucket],u.unsqueeze(2)).squeeze(2)+self.jb2[bucket]).clamp(0,1)
            return baseline+CP_SCALE*(values[:,0]+(y*self.j3[bucket]).sum(1)+self.jb3[bucket])
    return Net

class FastInputs:
    def __init__(self,t):
        self.t=t
        nc=t.nc
        self.table=torch.as_tensor(t.np.concatenate((nc.MG,nc.EG,nc.PHASE)),device='cuda',dtype=torch.int32)
        assert len(self.table)==1551
    def unpack(self,x):
        assert x.is_cuda and x.shape==(16384,36) and x.dtype==torch.int16 and x.is_contiguous()
        idx=x.new_empty((32768,32),dtype=torch.long)
        base=x.new_empty((16384,),dtype=torch.float32)
        bk=x.new_empty((16384,),dtype=torch.long)
        kernels()('unpack',2048,256,x,self.table,idx,base,bk)
        return idx[:16384],idx[16384:],base,bk,x[:,32].float()*self.t.SCALE,(x[:,35]>>8).float()
    def loss(self,net,x):
        first,second,base,bk,sc,r=self.unpack(x)
        pred=net(first,second,base,bk)
        return self.t.nc.loss_fn(pred,sc,r,torch.zeros_like(sc),self.t.LAM)

