"""Shared model / data utilities for the 'sage' spec NNUE (6144 inputs, 256 hidden, 8 buckets)."""
import os, glob, json, hashlib
import numpy as np
import torch, torch.nn as nn
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sl_spec
from sl_spec import QA, QB, CP_SCALE, PAD, MG, EG, PHASE

H = 256; NIN = 6144; NB = 8   # defaults ('sage' contract); models/np_eval take kb/hidden explicitly
OB = 8                        # output buckets (fixed)
SHARD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'shards')


def baseline_and_bucket(pieces, stm):
    """exact integer baseline (stm-relative) and output bucket, numpy, chunked."""
    n = len(pieces); base = np.empty(n, np.float32); bkt = np.empty(n, np.int8)
    for i in range(0, n, 1 << 20):
        p = pieces[i:i + (1 << 20)].astype(np.int64)
        valid = p != PAD
        phase = np.minimum(24, PHASE[p // 64].sum(1))
        b = (MG[p].sum(1).astype(np.int64) * phase + EG[p].sum(1).astype(np.int64) * (24 - phase)) // 24
        b = np.where(stm[i:i + (1 << 20)] == 0, b, -b)
        base[i:i + (1 << 20)] = b
        bkt[i:i + (1 << 20)] = np.minimum(7, np.maximum(0, (valid.sum(1) - 2) // 4))
    return base, bkt


def region_np(sq, kb):
    """king region of an (already colour-normalised) king square."""
    sq = np.asarray(sq)
    if kb == 1: return np.zeros_like(sq)
    if kb == 8: return 2 * (sq // 8 // 2) + (sq % 8 // 4)
    if kb == 16: return 4 * (sq // 8 // 2) + (sq % 8 // 2)     # 4 rank-pairs x 4 file-pairs
    raise ValueError(kb)


def load_shards(files):
    cols = {k: [] for k in ('pieces', 'stm', 'kings', 'score', 'result', 'src')}
    for f in files:
        d = np.load(f)
        n = len(d['score'])
        for k in cols: cols[k].append(d[k] if k in d.files else np.zeros(n, np.uint8))
    return {k: np.concatenate(v) for k, v in cols.items()}


def list_shards():
    return sorted(f for f in glob.glob(os.path.join(SHARD_DIR, '*.npz')) if '.tmp' not in f)


def split_files(files):
    """stable hash-based train/val split by shard (whole games stay together).
    returns train, val_sf, val_lichess"""
    import zlib
    h = lambda f: zlib.crc32(os.path.basename(f).encode())
    sf = [f for f in files if 'lichess' not in f]; li = [f for f in files if 'lichess' in f]
    def pick(fl, m):
        v = [f for f in fl if h(f) % m == 0]
        if len(v) < 2 and fl: v = sorted(fl, key=h)[:2]
        return v
    vs, vl = pick(sf, 6), pick(li, 40)
    val = set(vs + vl)
    return [f for f in files if f not in val], vs, vl


class Tables:
    """device lookup tables for feature construction."""
    def __init__(self, dev, kb=8):
        self.kb = kb
        p = np.arange(769)
        black = np.where(p == PAD, PAD, ((p // 64 + 6) % 12) * 64 + ((p % 64) ^ 56))
        self.black = torch.tensor(black, dtype=torch.long, device=dev)
        sq = np.arange(64)
        self.wreg = torch.tensor(region_np(sq, kb), dtype=torch.long, device=dev)
        self.breg = torch.tensor(region_np(sq ^ 56, kb), dtype=torch.long, device=dev)


def make_features(T, pieces, stm, kings):
    """pieces [B,32] long, stm [B] long (0 white), kings [B,2] long -> first, second [B,32] long (pad = kb*768)"""
    valid = pieces != PAD
    nin = T.kb * 768
    wr = T.wreg[kings[:, 0]]; br = T.breg[kings[:, 1]]
    w = torch.where(valid, wr[:, None] * 768 + pieces, torch.full_like(pieces, nin))
    b = torch.where(valid, br[:, None] * 768 + T.black[pieces], torch.full_like(pieces, nin))
    side = (stm == 1)[:, None]
    return torch.where(side, b, w), torch.where(side, w, b)


class SageNet(nn.Module):
    """kb king buckets x 768 -> hidden (per perspective, shared weights) -> SCReLU -> 8 output heads on [stm, other]."""
    def __init__(self, kb=8, hidden=512):
        super().__init__()
        self.kb, self.h, self.nin = kb, hidden, kb * 768
        self.w1 = nn.Parameter(torch.randn(self.nin, hidden) * 0.03)
        self.b1 = nn.Parameter(torch.zeros(hidden))
        self.w2 = nn.Parameter(torch.randn(OB, 2 * hidden) * 0.02 * (256 / hidden) ** 0.5)
        self.b2 = nn.Parameter(torch.zeros(OB))
        assert hidden==512 and kb==8
        n=7
        self.j1=nn.Parameter(torch.randn(8,n,1024)*.05)
        self.jb1=nn.Parameter(torch.full((8,n),.1))
        self.j2=nn.Parameter(torch.randn(8,16,n)*.35)
        self.jb2=nn.Parameter(torch.full((8,16),.1))
        self.j3=nn.Parameter(torch.randn(8,16)*.02)
        self.jb3=nn.Parameter(torch.zeros(8))
        self.qat = False

    @staticmethod
    def _ste(x, scale):
        return x + (torch.round(x * scale) / scale - x).detach()

    def forward(self, first, second, base, bucket):
        B = first.shape[0]
        w1, b1, w2, b2 = self.w1, self.b1, self.w2, self.b2
        if self.qat:      # fake-quantise to the exported integer grids (straight-through)
            w1, b1 = self._ste(w1, QA), self._ste(b1, QA)
            w2, b2 = self._ste(w2, QB), self._ste(b2, QB)
        table = torch.cat([w1, torch.zeros(1, self.h, device=w1.device, dtype=w1.dtype)], 0)
        idx = torch.cat([first, second], 0)                # [2B,32]
        acc = table[idx].sum(1) + b1                       # [2B,H]
        a = acc.clamp(0, 1).square()
        x = torch.cat([a[:B], a[B:]], 1)                   # [B,2H] (stm, other)
        out = (x * w2[bucket]).sum(1) + b2[bucket]
        u=(torch.bmm(self.j1[bucket],x.unsqueeze(2)).squeeze(2)+self.jb1[bucket]).clamp(0,1)
        y=(torch.bmm(self.j2[bucket],u.unsqueeze(2)).squeeze(2)+self.jb2[bucket]).clamp(0,1)
        return base + CP_SCALE * (out+(y*self.j3[bucket]).sum(1)+self.jb3[bucket])

    @torch.no_grad()
    def clip(self):
        self.w1.clamp_(-3.0, 3.0); self.b1.clamp_(-3.0, 3.0)
        self.w2.clamp_(-7.9, 7.9); self.b2.clamp_(-7.9, 7.9)


def load_npz_into(model, path):
    """initialise a SageNet from an exported weights.npz (e.g. the team's own old Sage net)."""
    z = np.load(path, allow_pickle=True); w1 = z['w1'].astype(np.float32); w2 = z['w2'].astype(np.float32)
    nin = model.nin; hid = model.h
    assert w1.shape == (nin + 1, hid), w1.shape
    with torch.no_grad():
        for key,param in model.named_parameters():
            if key.startswith('j'):param.copy_(torch.tensor(z[key]))
        model.w1.copy_(torch.tensor(w1[:nin] / QA)); model.b1.copy_(torch.tensor(w1[nin] / QA))
        w2 = w2.reshape(OB, 2 * hid + 1)
        model.w2.copy_(torch.tensor(w2[:, :2 * hid] / QB)); model.b2.copy_(torch.tensor(w2[:, 2 * hid] / QB))


def np_to_t(d, dev):
    """put a loaded dict on device with precomputed baseline/bucket"""
    base, bkt = baseline_and_bucket(d['pieces'], d['stm'])
    t = dict(
        pieces=torch.tensor(d['pieces'].astype(np.int16), device=dev),
        stm=torch.tensor(d['stm'], device=dev),
        kings=torch.tensor(d['kings'], device=dev),
        score=torch.tensor(d['score'].astype(np.float32), device=dev),
        src=torch.tensor(d['src'], device=dev),
        result=torch.tensor(d['result'], device=dev),
        base=torch.tensor(base, device=dev), bucket=torch.tensor(bkt, device=dev))
    return t


def batch_from(T, D, idx):
    p = D['pieces'][idx].long(); s = D['stm'][idx].long(); k = D['kings'][idx].long()
    first, second = make_features(T, p, s, k)
    return first, second, D['base'][idx], D['bucket'][idx].long(), D['score'][idx], D['result'][idx].float(), D['src'][idx]


def loss_fn(out, score, result, src, lam, K=400.0):
    """src==1 (lichess eval db: no game result) -> pure eval target (lambda=1)."""
    pred = torch.sigmoid(out / K)
    lamv = torch.where(src == 1, torch.ones_like(score), torch.full_like(score, lam))
    tgt = lamv * torch.sigmoid(score / K) + (1 - lamv) * (result + 1) * 0.5
    return ((pred - tgt) ** 2).mean()


# ---------------- export / integer eval -----------------
def contract_for(kb, hidden):
    if kb == 8 and hidden == 256:
        return sl_spec.contract('sage')
    c = dict(name='sage-k%d-h%d' % (kb, hidden), inputs=kb * 768, hidden=hidden, king_buckets=kb, output_buckets=8,
             version=sl_spec.VERSION, qa=QA, qb=QB, cp_scale=CP_SCALE, baseline_sha256=sl_spec.BASELINE_HASH,
             orientation='black: colour-swap, rank-flip XOR56; no file mirror',
             output_region='min(7,max(0,(pieces-2)//4))',
             output='B_stm + 400 * (dot(SCReLU(acc_stm,acc_other), head[bucket])+bias[bucket])')
    c['king_region'] = {1: '0', 16: '4*(rank//2)+(file//2)'}.get(kb, '2*(rank//2)+(file//4)')
    return c


def export_npz(model, path, extra_meta=None):
    kb, hid = model.kb, model.h; nin = kb * 768
    sd = {k: v.detach().cpu().double().numpy() for k, v in model.state_dict().items()}
    w1 = np.zeros((nin + 1, hid), np.int16)
    w1[:nin] = np.clip(np.rint(sd['w1'] * QA), -32767, 32767)
    b1 = np.clip(np.rint(sd['b1'] * QA), -32767, 32767).astype(np.int16)
    w1[nin] = b1                       # engine uses the pad row as the accumulator bias (b1 kept as a copy)
    w2 = np.zeros(OB * (2 * hid + 1), np.int16)
    for b in range(OB):
        o = b * (2 * hid + 1)
        w2[o:o + 2 * hid] = np.clip(np.rint(sd['w2'][b] * QB), -32767, 32767)
        w2[o + 2 * hid] = np.clip(np.rint(sd['b2'][b] * QB), -32767, 32767)
    meta = {'contract': contract_for(kb, hid), 'trained_from_scratch': True,
            'training': extra_meta or {}, 'labels': 'stockfish distillation'}
    joint={k:v.astype(np.float32) for k,v in sd.items() if k.startswith('j')}
    assert len(joint)==6 and all(np.isfinite(v).all() for v in sd.values())
    meta['contract'].update(name='sage-512-joint',joint=int(joint['j1'].shape[1]),
        output='B_stm + 400 * (direct + FP32 linear(clipped(linear(clipped(linear(x)))))); x=SCReLU(stm,other)')
    np.savez(path, **joint, w1=w1, b1=b1, w2=w2, b2=np.int32(0), mg=MG.astype(np.int32), eg=EG.astype(np.int32),
             metadata=np.array(json.dumps(meta, sort_keys=True)))
    return acc_bound(w1)


def acc_bound(w1):
    """worst-case |accumulator| over any <=30 features in one bucket (loose upper bound)."""
    nin = w1.shape[0] - 1; kb = nin // 768
    w = w1[:nin].astype(np.int64).reshape(kb, 768, -1)
    bias = w1[nin].astype(np.int64)
    pos = np.sort(np.maximum(w, 0), axis=1)[:, -30:].sum(1)
    neg = np.sort(np.maximum(-w, 0), axis=1)[:, -30:].sum(1)
    return int(max((bias + pos).max(), (-bias + neg).max()))


def np_features(pieces, stm, kings, kb):
    p = np.asarray(pieces, dtype=np.int64); valid = p != PAD
    black = ((p // 64 + 6) % 12) * 64 + ((p % 64) ^ 56)
    k = np.asarray(kings, dtype=np.int64)
    wr = region_np(k[:, 0], kb); br = region_np(k[:, 1] ^ 56, kb)
    w = np.where(valid, wr[:, None] * 768 + p, kb * 768)
    b = np.where(valid, br[:, None] * 768 + black, kb * 768)
    side = np.asarray(stm, dtype=bool)[:, None]
    bkt = np.minimum(7, np.maximum(0, (valid.sum(1) - 2) // 4)).astype(np.int64)
    return np.where(side, b, w), np.where(side, w, b), bkt


def np_eval(wz, pieces, stm, kings):
    """Integer eval exactly as zeval.evaluate's core (before material/50-move scaling): int cp, stm-relative.
    kb / hidden are inferred from w1's shape."""
    w1 = wz['w1']; w2 = wz['w2'].astype(np.int64); hid = w1.shape[1]; kb = (w1.shape[0] - 1) // 768
    mg, eg = wz['mg'], wz['eg']
    n = len(pieces); out = np.empty(n, np.int64)
    bias = w1[-1].astype(np.int32)[None]
    for i in range(0, n, 1024):
        p = pieces[i:i + 1024].astype(np.int64); s = np.asarray(stm[i:i + 1024]); kg = kings[i:i + 1024]
        first, second, bkt = np_features(p, s, kg, kb)
        a1 = bias + w1[first].astype(np.int32).sum(1) - (first == kb * 768).sum(1)[:, None] * bias
        a2 = bias + w1[second].astype(np.int32).sum(1) - (second == kb * 768).sum(1)[:, None] * bias
        a1 = np.clip(a1, 0, QA).astype(np.int64); a2 = np.clip(a2, 0, QA).astype(np.int64)
        phase = np.minimum(24, PHASE[p // 64].sum(1))
        base = (mg[p].sum(1).astype(np.int64) * phase + eg[p].sum(1).astype(np.int64) * (24 - phase)) // 24
        base = np.where(s == 0, base, -base)
        off = bkt * (2 * hid + 1)
        tot = w2[off + 2 * hid] * QA * QA
        ar = np.arange(hid)[None]
        tot = tot + (a1 * a1 * w2[off[:, None] + ar]).sum(1) + (a2 * a2 * w2[off[:, None] + hid + ar]).sum(1)
        if 'j1' in wz:
            x=np.concatenate((a1*a1,a2*a2),axis=1).astype(np.float64)/(QA*QA)
            for j in np.unique(bkt):
                mask=bkt==j
                u=np.clip(x[mask]@wz['j1'][j].T+wz['jb1'][j],0,1)
                y=np.clip(u@wz['j2'][j].T+wz['jb2'][j],0,1)
                v=y@wz['j3'][j]+wz['jb3'][j]
                tot[mask]+=np.rint(v*(QA*QA*QB)).astype(np.int64)
        out[i:i + 1024] = base + (tot * CP_SCALE) // (QA * QA * QB)
    return out
