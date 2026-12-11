import os,sys,time,tempfile
os.environ["NUMBA_CACHE_DIR"]=tempfile.mkdtemp()
d=os.path.abspath(sys.argv[1]); sys.path.insert(0,d); os.chdir(d)
t=time.perf_counter(); c=time.process_time()
import agent
print(f"{sys.argv[1]}: wall={time.perf_counter()-t:.2f}s cpu={time.process_time()-c:.2f}s")
