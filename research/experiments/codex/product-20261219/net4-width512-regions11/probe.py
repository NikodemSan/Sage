import subprocess,sys
procs=[]
for arm,cpu in [('counter8',2),('counter11',6)]:
    procs.append(subprocess.Popen([sys.executable,'-B','-u','-X','faulthandler','worker.py',arm,str(cpu)],stdout=open(arm+'-verified.jsonl','xb')))
codes=[p.wait() for p in procs]
assert codes==[0,0],codes

