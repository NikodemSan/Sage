"""Clock attribution for the instrumented search only. Do not include in a playing build."""
from llvmlite import ir
from numba import njit,int64
from numba.extending import intrinsic

@intrinsic
def ticks(typing_context):
    def emit(context,builder,sig,args):
        f=builder.module.globals.get('llvm.readcyclecounter')
        if f is None:
            f=ir.Function(builder.module,ir.FunctionType(ir.IntType(64),[]),name='llvm.readcyclecounter')
        return builder.call(f,())
    return int64(), emit

@njit(int64(int64[::1],int64),nogil=True,cache=False)
def mark(v,next_stage):
    now=ticks()
    k=v[12]
    if k>0:
        diff=now-v[13]
        if 0<=diff<=50000:
            v[64+k]+=diff
            v[16+k]+=1
        else:
            v[112+k]+=1
    v[13]=now
    v[12]=next_stage
    return now

@njit(int64(int64[::1],int64),nogil=True,cache=False)
def empty(v,n):
    first=mark(v,1)
    for j in range(n):
        mark(v,1+(j%3))
    return mark(v,0)-first
