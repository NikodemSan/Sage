"""Scripted UCI session against testing/sage_py_uci.py; prints timings and stderr S3E lines."""
import subprocess, sys, time, threading, os
PY = "<scratch>/venv/bin/python"
WRAP = sys.argv[1]; ROOT = sys.argv[2]
cmds = sys.argv[3:]
p = subprocess.Popen([PY, WRAP, ROOT], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
err = []
threading.Thread(target=lambda: [err.append(l.rstrip()) for l in p.stderr], daemon=True).start()
t0 = time.time()
def send(c): p.stdin.write(c + "\n"); p.stdin.flush()
def wait(tok):
    while True:
        l = p.stdout.readline()
        if not l: return None
        l = l.rstrip()
        if l.startswith(tok): return l
for c in cmds:
    t = time.time(); send(c)
    if c == "uci": r = wait("uciok")
    elif c == "isready": r = wait("readyok")
    elif c.startswith("go"): r = wait("bestmove")
    else: r = None
    print(f"{time.time()-t0:7.2f}s  > {c!r:70.70}  < {r}  ({(time.time()-t)*1000:.0f} ms)")
send("quit"); p.wait(10)
print("--- stderr ---"); print("\n".join(err[-30:]))
