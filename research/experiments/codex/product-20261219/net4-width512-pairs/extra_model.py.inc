    def forward(self, first, second, base, bucket, pair_ids):
        # Independent torch reference used only in diagnostics. Preserve the order
        # of the small sums for exact full-precision and fake-quantised checks.
        n=first.shape[0]
        w,p,b,v,h=self.w1,self.pair,self.b1,self.w2,self.b2
        if self.qat:
            w,p,b,v,h=[self._ste(t,q) for t,q in ((w,QA),(p,QA),(b,QA),(v,QB),(h,QB))]
        tab=torch.cat([w,w.new_zeros((1,self.h))])
        core=tab[torch.cat((first,second))].sum(1)
        add=p.new_zeros((2*n,256))
        pad=torch.cat((p,p.new_zeros((1,256))))
        for i in range(pair_ids.shape[1]):
            add=add+pad[pair_ids[:,i]]
        core=core+torch.nn.functional.pad(add,(0,256))
        hidden=(core+b).clamp(0,1).square()
        out=(torch.cat(hidden.chunk(2),1)*v[bucket]).sum(1)+h[bucket]
        return base+CP_SCALE*out


