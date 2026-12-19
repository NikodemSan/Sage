"""Prepare a complete pair of engines for a frozen-time screen. Run once after verification."""
from product_snapshot import snapshot, J, D, C, T
from configure import create,directory,sha
from pathlib import Path

def prepare():
    m=J(D/'build.json')
    assert m['source']==sha(Path(__file__).with_name('product_snapshot.py'))
    assert m['verification']==sha(T/'fast/run-4/verified.json') and m['cost']==sha(C/'sha256.json')
    ctrl=dict(path='net4-width512-fast/fast',network='04384baf00ee8e6cd9b7362168939c95d9a13893fdc8fe68425a2a5cbdd01982',shape=[6145,512],occupancy=True)
    trial=dict(ctrl,path=D.name+'/engine',network=m['hashes']['weights.npz'],shape=[6145,1024])
    for cfg,tag in ((ctrl,'base'),(trial,'product')):
        h=J(C/'sha256.json')
        for fn in m['hashes']:
            src=directory(cfg['path'])/fn
            if fn=='weights.npz':assert cfg['network']==sha(src)
            else:assert sha(src)==h[tag+'/'+fn]
    spec=dict(question='Can independently learned products with 1024 channels beat 512 squares after paying the measured runtime cost?',event='Sage 1024 product vs 512',clock='10+0.1',panel='net4-width512-match',pairs=300,changed=m['delta'],arms={'control':ctrl,'trial':trial})
    plan="""# Test 21 | Paired activation vs conventional 512

Codex, 18 December 2026 UTC. Local stage-one strength screen. Product 1024 is the trial arm. Source pin 5df4e2f5bfe9abeb8fe37f190eafb56ff0614f38 plus the exact Test 13 incremental occupancy and pawn key on both sides. Same 128 MiB TT, original time manager, no other search parameter changes. The training data, step count, initialization method and schedule match. Independent channels and a paired readout replace 512 direct squares, with no dense correction. One shared experiment with two intertwined architecture changes. See assessment for both models' identities and the checks. No fitted thresholds.

Fixed 600 games at 10+0.1. Reversed colours on all 300 uneven TWIC 1600 development starts used in earlier screens. Six isolated desktop Ryzen lanes, one per physical core starting at CPU 0. No early stop unless a technical fault invalidates play. No simultaneous heavy compute. Require all games and move logs verified by both runner and independent recount, legal moves, no fallback or time failure. Analyze whole opening pairs. A point estimate at least 52% with paired 95% bootstrap lower bound strictly above 50% warrants testing generalisation. This test cannot establish competition Elo and never changes the shared baseline. If inconclusive, review magnitude and uncertainty before allocating the next experiment. No re-fitting on these games.

Recreate from verified training with python -B product_match.py in net4-width512-trials, then freeze and launch once with SageOps on the Ryzen. Preserve full games, settings and logs, then run recount.py and profile_match.py separately. Phase or prefix comparisons are descriptive."""
    inputs=[('build.json',D.name+'/build.json'),('verified.json',T.name+'/fast/run-4/verified.json'),('deltas.json',T.name+'/fast/run-4/deltas.json'),('preflight.json',T.name+'/preflight.json'),('cost.json',C.name+'/summary.json'),('ready.json',T.name+'/ready.json'),('gpu.json',T.name+'/fast/ready.json'),('train.md',T.name+'/PLAN.md'),('product_snapshot.py','net4-width512-trials/product_snapshot.py'),('product_match.py','net4-width512-trials/product_match.py')]
    create('net4-product1024-match',spec,plan,inputs)
if __name__=='__main__':
    snapshot()
    prepare()
