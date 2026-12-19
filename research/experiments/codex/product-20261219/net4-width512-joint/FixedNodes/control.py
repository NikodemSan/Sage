"""Local entry point. Only 'start' can submit a SageOps job."""
import json, sys, subprocess, shutil
from setup_stage import ROOT, OUT, ENG, CPUS, LAUNCHER, validate, read

def status():
    f=OUT/'job-status.json'
    if not f.exists():
        print('Ready. No job has started.')
        return
    state=read(f)
    print('Fixed-node comparison is',state['status'])
    if state['status']=='verified':
        print((OUT/'Report.txt').read_text(encoding='utf-8'))
    elif state['status']=='running':
        def count(file):
            try:
                with file.open('rb') as f:return sum(line.endswith(b'\n') for line in f)
            except FileNotFoundError:return 0
        searched=sum(max(0,count(OUT/f'cpu{c}/search.jsonl')-1) for c in CPUS)
        graded=sum(count(OUT/f'cpu{c}/grades.jsonl') for c in CPUS)
        print(f'{searched}/720 positions searched. {graded} disagreements graded.')
        print('Startup includes Python compilation. Reopen Status.cmd to refresh.')
    else:
        print(state)
        print('Logs and partial results are preserved in',OUT)

def main():
    mode=sys.argv[1:]
    if mode==['status']:return status()
    if mode not in (['check'],['start']):raise SystemExit('Use check, start or status.')
    if (OUT/'job-status.json').exists():
        status()
        raise SystemExit('This experiment already has a job. It will not be restarted.')
    plan=validate()
    if shutil.disk_usage(ROOT).free<2**30:raise RuntimeError('Less than 1 GiB free')
    cmd=[sys.executable,'-B',str(LAUNCHER),str(ROOT/'runner.py'),str(ENG),str(OUT)]
    result=json.loads(subprocess.check_output(cmd+['--dry-run']))
    assert result['would_launch']==plan['lanes']==CPUS
    print('Ready. Six physical cores, 720 positions, two 512 networks, matched node limits.',flush=True)
    if mode==['check']:
        print('Dry run only. No benchmark launched.')
        return
    result=json.loads(subprocess.check_output(cmd))
    print('Started the independent Fixed-node comparison job. Supervisor PID',result['pid'])
    print('You can close this window. Keep the PC awake and avoid other heavy workloads.')
    print('Double-click Status.cmd for progress or results. The final report will be in evidence/Report.txt.')
if __name__=='__main__':main()
