"""Train the 'sage' NNUE on Stockfish-labelled shards (MPS).  Example:
python train.py --out nets/sf_v1.npz --epochs 8 --max_shards 0
"""
import argparse, time, os, math, json
import numpy as np, torch
from nnue_common import *

ap = argparse.ArgumentParser()
ap.add_argument('--out', default='nets/sf_v1.npz')
ap.add_argument('--epochs', type=int, default=8)
ap.add_argument('--batch', type=int, default=16384)
ap.add_argument('--lr', type=float, default=2e-3)
ap.add_argument('--lr_end', type=float, default=2e-5)
ap.add_argument('--lam', type=float, default=0.8)
ap.add_argument('--K', type=float, default=400.0)
ap.add_argument('--max_shards', type=int, default=0)
ap.add_argument('--max_steps', type=int, default=0, help='debug: stop early')
ap.add_argument('--init', default='', help='initialise weights from a .pt checkpoint (same arch)')
ap.add_argument('--init_npz', default='', help='initialise from an exported weights.npz (same arch), e.g. the old Sage net')
ap.add_argument('--kb', type=int, default=8, choices=[1, 8, 16], help='king buckets (engine currently supports 8)')
ap.add_argument('--hidden', type=int, default=256, choices=[256, 512, 1024])
ap.add_argument('--qat_frac', type=float, default=0.0, help='fraction of final steps trained with fake-quant (QAT)')
ap.add_argument('--ckpt', default='ckpt/last.pt')
ap.add_argument('--shard_glob', default='', help='only shards whose name contains this substring')
ap.add_argument('--no_lichess', action='store_true')
ap.add_argument('--max_lichess_shards', type=int, default=0, help='cap the number of lichess TRAIN shards (memory)')
ap.add_argument('--lichess_offset', type=int, default=0, help='with --max_lichess_shards: skip this many lichess train shards first')
ap.add_argument('--sf_repeat', type=int, default=1, help='oversample own self-play (src 0) positions this many times per epoch')
ap.add_argument('--eg_repeat', type=int, default=1, help='oversample endgame / opposite-bishop positions (nnue_common.endgame_mask) this many times per epoch')
a = ap.parse_args()
dev = 'mps'
torch.manual_seed(0); np.random.seed(0)

files = list_shards()
if a.shard_glob: files = [f for f in files if a.shard_glob in f]
if a.no_lichess: files = [f for f in files if 'lichess' not in f]
if a.max_shards: files = files[:a.max_shards]
tfiles, vsf, vli = split_files(files)
vfiles = vsf + vli
if a.max_lichess_shards:
    li = [f for f in tfiles if 'lichess' in f]
    tfiles = [f for f in tfiles if 'lichess' not in f] + li[a.lichess_offset:a.lichess_offset + a.max_lichess_shards]
print('train shards', len(tfiles), 'val shards sf/lichess', len(vsf), len(vli), flush=True)
t0 = time.time()
TDn = load_shards(tfiles)
EGM = endgame_mask(TDn['pieces']) if a.eg_repeat > 1 else None
TD = np_to_t(TDn, dev); del TDn
VD = np_to_t(load_shards(vfiles), dev)
N = len(TD['score']); NV = len(VD['score'])
EPI = torch.arange(N, device=dev)                       # epoch index pool (self-play optionally repeated)
if a.sf_repeat > 1:
    sfi = torch.nonzero(TD['src'] == 0).flatten()
    EPI = torch.cat([EPI] + [sfi] * (a.sf_repeat - 1))
    print('sf_repeat %d: epoch size %d (self-play %d)' % (a.sf_repeat, len(EPI), len(sfi)), flush=True)
if EGM is not None:
    egi = torch.tensor(np.nonzero(EGM)[0], device=dev)
    EPI = torch.cat([EPI] + [egi] * (a.eg_repeat - 1))
    print('eg_repeat %d: %d endgame/OCB positions (%.1f%%), epoch size %d' % (a.eg_repeat, len(egi), 100 * len(egi) / N, len(EPI)), flush=True)
NE = len(EPI)
print('loaded N=%d val=%d in %.0fs' % (N, NV, time.time() - t0), flush=True)
T = Tables(dev, a.kb)
model = SageNet(a.kb, a.hidden).to(dev)
if a.init: model.load_state_dict(torch.load(a.init, map_location=dev))
if a.init_npz: load_npz_into(model, a.init_npz)
opt = torch.optim.Adam(model.parameters(), lr=a.lr)
spe = NE // a.batch; total = a.epochs * spe
if a.max_steps: total = min(total, a.max_steps)
sched = lambda s: a.lr_end + 0.5 * (a.lr - a.lr_end) * (1 + math.cos(math.pi * min(1, s / total)))

@torch.no_grad()
def validate():
    model.eval(); tot = [0.0, 0.0]; n = [0, 0]
    for i in range(0, NV, 32768):
        idx = torch.arange(i, min(NV, i + 32768), device=dev)
        f, s, b, bk, sc, r, sr = batch_from(T, VD, idx)
        out = model(f, s, b, bk)
        for src in (0, 1):
            m = sr == src
            if m.any():
                tot[src] += loss_fn(out[m], sc[m], r[m], sr[m], a.lam, a.K).item() * int(m.sum()); n[src] += int(m.sum())
    model.train()
    global last_val_sf, last_val_li
    last_val_sf = tot[0] / max(n[0], 1); last_val_li = tot[1] / max(n[1], 1)
    return (tot[0] + tot[1]) / max(n[0] + n[1], 1)

step = 0; t0 = time.time(); os.makedirs('ckpt', exist_ok=True)
print('val loss (init) %.5f' % validate(), flush=True)
done = False
for ep in range(a.epochs):
    perm = EPI[torch.randperm(NE, device=dev)]; run = 0.0; cnt = 0
    for bi in range(spe):
        for g in opt.param_groups: g['lr'] = sched(step)
        idx = perm[bi * a.batch:(bi + 1) * a.batch]
        if a.qat_frac > 0 and not model.qat and step >= (1 - a.qat_frac) * total:
            model.qat = True; print('QAT on from step', step, flush=True)
        f, s, b, bk, sc, r, sr = batch_from(T, TD, idx)
        loss = loss_fn(model(f, s, b, bk), sc, r, sr, a.lam, a.K)
        opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); model.clip()
        step += 1
        if step % 50 == 0:
            run += loss.item(); cnt += 1
        if step % 500 == 0:
            print('ep %d step %d/%d loss %.5f lr %.2e  %.0f pos/s' % (ep, step, total, run / max(cnt, 1), sched(step), step * a.batch / (time.time() - t0)), flush=True)
            run = 0.0; cnt = 0
        if a.max_steps and step >= a.max_steps: done = True; break
    v = validate()
    print('=== epoch %d val loss %.5f  [selfplay %.5f lichess %.5f] (%.0fs)' % (ep, v, last_val_sf, last_val_li, time.time() - t0), flush=True)
    torch.save(model.state_dict(), a.ckpt)
    if done: break
meta = dict(sf_repeat=a.sf_repeat, eg_repeat=a.eg_repeat, init_npz=os.path.basename(a.init_npz), lr=a.lr, kb=a.kb, hidden=a.hidden, qat_frac=a.qat_frac, epochs=a.epochs, steps=step, positions_train=int(N), lam=a.lam, K=a.K, batch=a.batch, val_loss=v, val_loss_selfplay=last_val_sf, val_loss_lichess=last_val_li)
bound = export_npz(model, a.out, meta)
print('exported', a.out, 'acc bound', bound, flush=True)
