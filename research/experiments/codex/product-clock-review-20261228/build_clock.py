"""Derive the clock candidate from an exact, staged copy of the incumbent player."""
import argparse
import hashlib
import json
from pathlib import Path

def change(text, old, new):
    if text.count(old)!=1:
        raise ValueError(f'expected one {old!r}')
    return text.replace(old,new)

def agent(text):
    return change(text, '    move,score,depth=ENGINE.search(fen,soft,hard)', '''    last = ENGINE.last_info
    previous = None
    if (ENGINE.game_hashes and last.get('game_ply') == board.ply() - 2
            and not last.get('forced_move') and not last.get('fallback')
            and not last.get('partial_iteration_used')):
        previous = last.get('score_cp')
    move,score,depth=ENGINE.search(fen,soft,hard,previous_score=previous,clock_ms=time_left_ms)
    ENGINE.last_info['game_ply'] = board.ply()''')

def search(text):
    text=change(text, '               avoid_revisit: bool = False, allow_rescue: bool = True) -> tuple[str, int, int]:',
        '''               avoid_revisit: bool = False, allow_rescue: bool = True,
               previous_score: int | None = None, clock_ms: int = 0) -> tuple[str, int, int]:''')
    text=change(text, '        prev_score = 0', '''        prev_score = 0
        extra_limit = 0.0
        extra_info = None''')
    text=change(text, '''            if elapsed > limit:
                break
            depth += 1''', '''            if extra_limit:
                if elapsed >= extra_limit:
                    break
            elif elapsed > limit:
                extra_limit, cap = recovery_budget(previous_score, int(score), elapsed, clock_ms, hard_ms)
                if extra_limit == 0.0 or depth >= max_depth:
                    break
                extra_info = (depth, int(score), int(self.sinfo[zs.SI_NODES]), elapsed, extra_limit, cap)
                self.tinfo[0] = min(self.tinfo[0], t0 + cap / 1000.0)
            depth += 1''')
    text=change(text, '        self.last_info = normal_info', '''        if extra_info is not None:
            normal_info['recovery'] = extra_info
        self.last_info = normal_info''')
    text += '''

def recovery_budget(previous_score, score, elapsed_ms, clock_ms, hard_ms):
    """Return one new soft target and a tighter cap, both from the original start."""
    if (previous_score is None or clock_ms < 20000 or abs(previous_score) > 200
            or abs(score) > 130 or previous_score - score < 20
            or elapsed_ms <= 0 or elapsed_ms >= min(0.08 * clock_ms, 0.5 * hard_ms)):
        return 0.0, 0.0
    cap = min(3.0 * elapsed_ms, 0.15 * clock_ms, 0.9 * hard_ms)
    return min(2.0 * elapsed_ms, 0.8 * cap), cap
'''
    return text

def build(source, trial):
    if trial.exists():
        raise FileExistsError(trial)
    out={}
    for name,fn in [('agent.py',agent),('zengine.py',search)]:
        path=source/name
        dst=trial/name
        before=path.read_bytes()
        after=fn(before.decode('utf-8').replace('\\r\\n','\\n')).encode('utf-8')
        compile(after,str(dst),'exec')
        out[name]=(before,after)
    trial.mkdir()
    manifest={}
    for name,(before,after) in out.items():
        (trial/name).write_bytes(after)
        manifest[name]={'before':hashlib.sha256(before).hexdigest(),'after':hashlib.sha256(after).hexdigest()}
    print(json.dumps(manifest,indent=2,sort_keys=True))

if __name__=='__main__':
    args=argparse.ArgumentParser(description='Emit changed files only, keeping the source read-only')
    args.add_argument('source',type=Path)
    args.add_argument('trial',type=Path)
    opts=args.parse_args()
    build(opts.source,opts.trial)
