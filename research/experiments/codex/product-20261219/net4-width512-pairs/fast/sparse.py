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

@lru_cache(None)
def lut(device):
    import pair_index
    return torch.from_numpy(pair_index.lookup()).to(device)

def active_rows(idx):
    assert idx.is_cuda and idx.is_contiguous() and idx.dtype==torch.long and idx.shape==(32768,32)
    out=idx.new_empty((32768,128),dtype=torch.int16)
    kernels()('pair_ids',4096,256,idx,lut(idx.device),out)
    return out

class PairSparse(torch.autograd.Function):
    @staticmethod
    def forward(ctx,idx,w,p):
        assert w.is_cuda and w.shape==(6144,512) and p.shape==(1488,256)
        assert all(t.device==idx.device and t.is_contiguous() and t.dtype==torch.float32 for t in (w,p))
        rows=active_rows(idx)
        ctx.save_for_backward(idx,rows)
        a=w.new_empty((32768,512))
        kernels()('read_four',16384,256,idx,w,a)
        kernels()('pair_forward',32768,256,rows,p,a)
        return a
    @staticmethod
    def backward(ctx,grad):
        idx,rows=ctx.saved_tensors
        dw=grad.new_zeros((6144,512))
        dp=grad.new_zeros((1488,256))
        g=grad.contiguous()
        kernels()('add_rows',32768,512,idx,g,dw)
        kernels()('pair_backward',32768,256,rows,g,dp)
        return None,dw,dp

def model_class(base,method):
    assert method=='fused'
    class Net(base):
        def forward(self,first,second,baseline,bucket):
            from nnue_common import CP_SCALE,QA,QB
            w,p,b,v,h=self.w1,self.pair,self.b1,self.w2,self.b2
            if self.qat:
                w,p,b,v,h=[self._ste(t,q) for t,q in ((w,QA),(p,QA),(b,QA),(v,QB),(h,QB))]
            acc=PairSparse.apply(torch.cat((first,second)),w,p)
            return baseline+CP_SCALE*(Head.apply(acc,b,v,bucket)+h[bucket])
    return Net



class Head(torch.autograd.Function):
    @staticmethod
    def forward(ctx,acc,bias,v,bk):
        assert acc.shape==(32768,512) and bias.shape==(512,) and v.shape==(8,1024) and bk.shape==(16384,)
        assert all(p.is_contiguous() and p.device==acc.device and p.dtype==torch.float32 for p in (acc,bias,v))
        assert bk.dtype==torch.long and bk.device==acc.device and bk.is_contiguous()
        out=acc.new_empty((16384,1024))
        kernels()('head',32768,512,acc,bias,v,bk,out)
        ctx.save_for_backward(acc,bias,v,bk)
        return out.sum(1)
    @staticmethod
    def backward(ctx,g):
        acc,bias,v,bk=ctx.saved_tensors
        q=torch.empty_like(acc)
        tmp=acc.new_empty((512,8,1024))
        kernels()('reverse_head',1024,512,acc,bias,v,bk,g.contiguous(),q,tmp)
        return q,q.sum(0),tmp.sum(0),None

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

