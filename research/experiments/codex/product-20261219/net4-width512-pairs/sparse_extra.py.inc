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


