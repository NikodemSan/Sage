import os, sys
def write_perf_map(modules):
    ents=[]
    for mod in modules:
        for name in dir(mod):
            disp=getattr(mod,name)
            if not hasattr(disp,'overloads'): continue
            for sig,cres in list(disp.overloads.items()):
                try:
                    lib=cres.library; fn=cres.fndesc.llvm_func_name
                    addr=lib.get_pointer_to_function(fn)
                    if addr: ents.append((addr,f"{mod.__name__}.{name}"))
                except Exception as e:
                    pass
    ents.sort()
    with open(f"/tmp/perf-{os.getpid()}.map","w") as f:
        for i,(a,n) in enumerate(ents):
            size=(ents[i+1][0]-a) if i+1<len(ents) and ents[i+1][0]-a<1<<20 else 4096
            f.write(f"{a:x} {size:x} {n}\n")
    print("perfmap",len(ents),file=sys.stderr)
