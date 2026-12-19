"""Fixed sample, data-quality gates and survey parity checks. No training decisions."""
from collections import Counter
import json
import random
import sys

import pairs as p
import quarantine as q
from pairs import ROOT, LABEL, sha, read, check, np, digest

MiB = 1024**2
N = 256
SEED = 19122603
PILOT = ROOT/'pilot'
MAX_FRAME = 32*MiB
MAX_WIRE = 3*1024**3
SOURCE = dict(url='https://database.lichess.org/lichess_db_eval.jsonl.zst',
              etag='"6b0fc34a-54046f32a"', size=22553228074)
PIN = '119e771054a1a312839841274323caae9efb41a94ae3b3188f9b3afac96599ba'
NET = ('04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',
       'b79b436f52db150db3ebed71172d80c88e9c16dee2babf6f78708534df212bd2')
TEACHER = 'c86215fa1977d53b82ed854540a4c7b025be4cd042276c85ba3de53fb9118911'

def survey():
    check(sha(LABEL/'selection.json') == PIN, 'probe selection pin')
    selection = read(LABEL/'selection.json')
    for name, value in selection['files'].items():
        check(sha(LABEL/name) == value, name)
    locked = read(LABEL/'format-sha256.json')
    for name in ('prefix.py','format.py','sample.py','sampled.json','sample.json','format.json'):
        check(sha(LABEL/name) == locked[name], name)
    s = read(LABEL/'sampled.json')
    check(len(s['frames']) == 16 and s['archive'] == SOURCE ==
          dict(url=p.url, etag=p.etag, size=p.size), 'archive identity')
    return s

def exclusion_ranges(s):
    # Reject anything touching prefix bytes, including the partially seen next frame.
    first = read(LABEL/'sample.json')
    stop = int(first['headers']['Content-Length'])
    check(first['headers']['ETag'] == p.etag and stop == 8*MiB, 'prefix')
    spans = [(0,stop)]
    for x in s['frames']:
        h = x['info']
        spans.append((h['start'],h['start']+h['bytes']))
    return spans

def design(s):
    """Independent of player scores. Each 16-stratum block gets one holdout."""
    rng = random.Random(SEED)
    excluded = exclusion_ranges(s)
    hold = {j + rng.randrange(16) for j in range(0,N,16)}
    tasks = []
    for i in range(N):
        lo, hi = i*p.size//N, (i+1)*p.size//N
        quarter = (hi-lo)//4
        # Leave sufficient separation for any two allowed compressed frames.
        for _ in range(100):
            pos = rng.randrange(max(lo+quarter, excluded[0][1]+MAX_FRAME),
                                min(hi-quarter,p.size-MAX_FRAME))
            if all(not a<=pos<b for a,b in excluded):
                break
        else:
            raise RuntimeError('stratum fully excluded')
        if i:
            check(tasks[-1]['target']+MAX_FRAME < pos, 'candidate frame overlap')
        tasks.append(dict(i=i, target=pos, split='holdout' if i in hold else 'train'))
    check(len(hold)==16 and len(tasks)==256, 'split')
    return tasks

def validate_span(task, info):
    start, n = info['start'], info['bytes']
    check(12 < n <= MAX_FRAME and start <= task['target'] < start+n <= p.size,
          'frame does not cover target')
    check(all(start >= b or start+n <= a for a,b in RANGES), 'survey/prefix contamination')
    check(info['sha256'] not in FORBIDDEN, 'repeated survey frame')
    check(info['payload'] != PREFIX_PAYLOAD, 'prefix payload')
    check(info['task'] == task, 'wrong task')

def grade(rec):
    hi, lo = rec['hi'], rec['lo']
    gate = dict(teacher=hi['all']['agree']>=.70, advantage=hi['all']['static_gain']>=4,
                uncertainty=hi['intervals']['static_gain'][0]>1,
                colors=min(hi[x]['static_gain'] for x in ('white','black'))>0,
                shallow=lo['all']['static_gain']>0, crowded=hi['crowded']['static_gain']>0,
                search=hi['all']['d10_gain']>0)
    check(hi['all']['n']==lo['all']['n']==1536 and hi['crowded']['n']==1175, 'pilot sample')
    check(rec['gate']==gate and all(gate.values()) and rec['passed'] is True,
          'label utility screen did not pass')
    return hi['all']['agree']

def gates():
    """Both original and Product must independently pass before the first HTTP request."""
    first, second = LABEL/'quality', LABEL/'product'
    a, b = first/'result.json', second/'result.json'
    check(a.is_file() and b.is_file(), 'missing quality or Product result, no fetch permitted')
    one, two = read(a), read(b)
    check(grade(one)==grade(two) and two['both'] is True, 'inconsistent screens')
    before, after = read(first/'lock.json'), read(second/'lock.json')
    check(before['engine']['weights.npz']==NET[0] and after['net']['weights.npz']==NET[1],
          'model pins')
    check(before['teacher']==TEACHER and before['files']['probes.json']==after['rows']==q.LABELS,
          'teacher or labels')
    check(one['archive']==sha(first/'ok.json')==after['checks'] and sha(a)==after['prior'],
          'source lock')
    check(after['plan']==sha(LABEL/'RELEVANCE.md') and after['code']==sha(LABEL/'auxiliary.py'),
          'auxiliary code or plan changed')
    for name, value in before['files'].items():
        check(sha(LABEL/name)==value, 'primary code or plan changed')
    files = read(first/'ok.json')
    check(len(files)==1543 and files['lock.json']==sha(first/'lock.json') and
          len(two['files'])==6, 'incomplete grading evidence')
    # Assessment scripts already verified teacher decisions. Recheck the six Product lanes.
    for name, value in two['files'].items():
        check(sha(second/name)==value, 'product decision evidence changed')
    return {k:sha(LABEL/k) for k in ('quality/result.json','product/result.json',
                                    'quality/lock.json','product/lock.json','quality/ok.json')}

def plan():
    check(sys.version_info[:2]==(3,12) and p.chess.__version__=='1.11.2', 'use training venv')
    return dict(schema=1, source=SOURCE, seed=SEED, tasks=design(SURVEY),
                excluded_ranges=[list(item) for item in RANGES], selection=PIN,
                versions=dict(python=sys.version, chess=p.chess.__version__,
                              zstd=p.z.__version__, numpy=np.__version__),
                code={n:sha(ROOT/n) for n in ('build.py','pairs.py','quarantine.py',
                                             'policy.py','frames.py','finish.py','PLAN.md')},
                protected=q.inputs(), gates=gates())

def pair_fixture(r):
    """Reconstruct just the two eligible continuations from frozen probes."""
    board = p.chess.Board(r['fen'])
    lines = []
    for fen, cp, m, reply in r['child']:
        board.push_uci(m)
        check(board.fen()==fen and board.parse_uci(reply), 'probe continuation')
        lines.append(dict(cp=cp if board.turn else -cp, line=m+' '+reply))
        board.pop()
    return dict(fen=' '.join(r['fen'].split()[:4]),
                evals=[dict(depth=r['depth'], knodes=r['knodes'], pvs=lines)])

def preflight():
    """Full checks only after gates. Never emit pilot examples to training files."""
    s = SURVEY['frames'][6]
    raw = (LABEL/'ranges/frame6.zst').read_bytes()
    check(digest(raw)==s['info']['sha256'], 'preflight frame')
    plain = p.decode(raw)
    check(digest(plain)==s['info']['plain'], 'preflight plain')
    rows, keys, lines, count = p.candidates(plain, reference=True)
    ref = read(LABEL/'selection.json')['counts'][6]
    check(len(rows)==ref[1] and ref[0]==6 and count['complete']==s['counts']['complete'],
          'preflight yield')
    check(np.array_equal(p.packed_keys(rows.reshape(-1,36)),keys[:,1:].reshape(-1)),
          'preflight key roundtrip')
    probes = read(LABEL/'probes.json')
    for t in probes:
        rec = pair_fixture(t)
        e = p.sorted_candidate(rec, Counter())
        pair = p.fast_pair(rec,e,Counter())
        expected = [p.fen_key(f) for f in (t['fen'],t['child'][0][0],t['child'][1][0])]
        check(pair and pair[1]==expected and pair==p.baseline(rec,e), 'frozen probe mismatch')
        if t['frame']==6:
            j = np.searchsorted(lines,t['line'])
            check(lines[j]==t['line'] and np.array_equal(rows[j],pair[0]) and
                  np.array_equal(keys[j],np.array(expected,'<u8')), 'frame provenance')
    return dict(reference_frame=6, rows=len(rows), counts=count, probes=len(probes),
                row_sha256=digest(rows), key_sha256=digest(keys), line_sha256=digest(lines))

SURVEY = survey()
RANGES = exclusion_ranges(SURVEY)
FORBIDDEN = {x['info']['sha256'] for x in SURVEY['frames']}
PREFIX_PAYLOAD = read(LABEL/'format.json')['frame']['source']
