"""Run one bounded extraction after both independent utility screens pass."""
import argparse
import concurrent.futures as cf
import ctypes
import json
import multiprocessing as mp
import os
import shutil
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import frames
import finish
import policy as d
import quarantine as q
from pairs import ROOT, check, get, read, save, sha, np

DEST = d.PILOT
MARKER = DEST/'manifest.json'
PAUSE = ROOT/'pause.request'

class Paused(Exception):
    pass

@contextmanager
def exclusive():
    """OS lock automatically released on exit, including abrupt interruption."""
    with (ROOT/'source.lock').open('a+b') as fp:
        fp.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(fp.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(fp.fileno(),fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield

def free_mib():
    if os.name!='nt':
        return 8192
    fields = (ctypes.c_uint64 * 8)()
    fields[0] = ctypes.sizeof(fields)
    check(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(fields)), 'memory status')
    return fields[2]//d.MiB

def pause():
    if PAUSE.exists():
        raise Paused('pause requested')
    if free_mib() < 1536 or shutil.disk_usage(ROOT).free < 2*1024**3:
        raise Paused('resource floor, resume with more free RAM/disk space')

def collect(lock, parts, workers, connections):
    """Bounded in-flight work, independent HTTP and CPU pools, no archive-size queue."""
    pending = {}
    done = {}
    tasks = sorted(lock['plan']['tasks'], key=lambda t:(t['split']!='holdout',t['i']))
    next_task = wire = 0
    prior = None
    archive = DEST/'frames'
    archive.mkdir(exist_ok=True)
    context = mp.get_context('spawn')
    lanes = context.Queue()
    for k in range(workers):
        lanes.put(2*k)
    # Successful requested bytes in this invocation, plus a final retained-archive cap.
    budget_lock = threading.Lock()
    requested = 0
    def request(lo,hi):
        nonlocal requested
        pause()
        with budget_lock:
            requested += hi-lo
            check(requested <= d.MAX_WIRE, 'request volume exceeded')
        return get(lo,hi)
    with cf.ThreadPoolExecutor(connections) as network, cf.ThreadPoolExecutor(1) as scan, \
         cf.ProcessPoolExecutor(workers,mp_context=context,initializer=frames.initialize,
                                initargs=(lanes,)) as pool:
        while len(done) < len(tasks):
            pause()
            if prior is not None and prior.done():
                prior.result()
            while next_task<len(tasks) and len(pending)<workers+connections and \
                  sum(k=='fetch' for k,_ in pending.values())<connections:
                task = tasks[next_task]
                next_task += 1
                pending[network.submit(frames.fetch,archive,task,request)] = 'fetch',task
            check(pending, 'no pending frames')
            for f in cf.wait(pending,return_when=cf.FIRST_COMPLETED).done:
                stage,t = pending.pop(f)
                result = f.result()
                pause()
                if stage=='fetch':
                    wire += result['wire']
                    check(wire<=d.MAX_WIRE, 'retained byte cap exceeded')
                    pending[pool.submit(frames.convert,archive,t,result)] = 'convert',t
                else:
                    done[t['i']] = result
                    if len(done)%8==0:
                        print('frames',len(done),'of',len(tasks),'pairs',
                              sum(r['counts']['pair'] for r in done.values()),
                              'MiB selected',wire//d.MiB,flush=True)
                    if prior is None:
                        held = finish.ordered(done,'holdout')
                        if len(held)==16:
                            prior = scan.submit(finish.previous,DEST,held,parts,pause)
        check(not pending and prior is not None, 'incomplete extraction')
        matches, previous = prior.result()
    lanes.close()
    return done,matches,previous

def inspect(lock, parts):
    m = read(MARKER)
    check(m['schema']==1 and m['complete'] and read(DEST/'lock.json')==lock, 'manifest/lock')
    recs = {}
    for t in lock['plan']['tasks']:
        path, marker, _, _ = frames.paths(DEST/'frames',t)
        meta = read(marker)
        d.validate_span(t,meta)
        check(sha(path)==meta['sha256'], 'compressed source changed')
        recs[t['i']] = frames.result(DEST/'frames',t,meta)
    hits, prior = finish.previous(DEST,finish.ordered(recs,'holdout'),parts,pause)
    check(m['exclusions']['prior']==prior and prior['rows']==811597824, 'prior corpus exclusion')
    known = np.unique(np.concatenate(list(q.protected().values())))
    check(np.array_equal(known,finish.load_checked(DEST,m['exclusions']['protected'],'<u8',())),
          'protected set changed')
    finish.verify(DEST,m,recs,hits)
    return m

def run(args):
    if args.action=='pause':
        PAUSE.touch()
        print('Pause requested. The in-flight frames will finish.')
        return
    if args.action=='plan':
        print(json.dumps(dict(seed=d.SEED, tasks=d.design(d.SURVEY),
              exclude=d.RANGES, source=d.SOURCE),indent=2))
        return
    with exclusive():
        # No upstream requests, large reads, pilot directories or CPU worker until both pass.
        plan = d.plan()
        if args.action=='resume' and PAUSE.exists():
            PAUSE.replace(ROOT/'pause.acknowledged')
        pause()
        if not MARKER.exists() and args.action=='verify':
            raise RuntimeError('No completed pilot. Verification never starts extraction.')
        parts = q.key_index()
        lock = dict(plan=plan, previous=parts)
        if MARKER.exists():
            return inspect(lock,parts)
        if free_mib() < 2150+300*args.workers or shutil.disk_usage(ROOT).free<6*1024**3:
            raise Paused('insufficient initial headroom, reduce --workers or free resources')
        DEST.mkdir(exist_ok=True)
        path = DEST/'lock.json'
        if path.exists():
            check(read(path)==lock, 'resume inputs changed')
        else:
            save(path,lock)
        checkpath = DEST/'preflight.json'
        if not checkpath.exists():
            print('Checking frame 6 against reference and all frozen probes',flush=True)
            save(checkpath,d.preflight())
        pre = read(checkpath)
        check(pre['rows']==3925 and pre['probes']==1536, 'preflight incomplete')
        groups = q.protected()
        print('Protected boards by source', {k:len(v) for k,v in groups.items()},flush=True)
        records,matches,prior = collect(lock,parts,args.workers,args.connections)
        pause()
        n = sum(r['counts']['pair'] for r in records.values())
        if free_mib()<1800+n*750//d.MiB:
            raise Paused('insufficient free RAM for final deduplication')
        arrays, exclusions = finish.assemble(DEST,records,groups,matches,prior,pause)
        m = finish.manifest(DEST,records,arrays,exclusions)
        finish.verify(DEST,m,records,matches)
        check(d.plan()==plan and read(path)==lock and q.key_index()==parts, 'inputs changed during run')
        pause()
        save(MARKER,m)
        return m

if __name__=='__main__':
    a = argparse.ArgumentParser()
    a.add_argument('action',choices=['plan','run','pause','resume','verify'])
    a.add_argument('--workers',type=int,default=6,choices=range(1,7))
    a.add_argument('--connections',type=int,default=2,choices=(1,2))
    start = time.monotonic()
    try:
        summary=run(a.parse_args())
    except Paused as e:
        print('Paused:',e,flush=True)
        raise SystemExit(75)
    if summary is not None:
        print('Verified', {name:o['rows'] for name,o in summary['arrays'].items()},
              'manifest sha256',sha(MARKER),'seconds',round(time.monotonic()-start,1))
