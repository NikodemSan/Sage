#!/usr/bin/env python3
import re, json, glob, os, statistics as st, collections
HOME = os.path.expanduser("~/sage/results")
out = {}
for f in sorted(glob.glob(f"{HOME}/cloud_*_vs_taha.log")):
    tag = os.path.basename(f).replace("cloud_", "").replace("_vs_taha.log", "")
    sage = []; taha = []
    for line in open(f, errors="replace"):
        if line.startswith("S3E "):
            m = re.match(r"S3E (\S+) d(\d+) s(-?\d+) n(\d+) t([\d.]+) stop(\d)", line)
            if m: sage.append(dict(d=int(m[2]), s=int(m[3]), n=int(m[4]), t=float(m[5]), stop=int(m[6])))
            elif "tablebase" in line: sage.append(dict(tb=1))
        elif line.startswith('{"event":"move"'):
            try: e = json.loads(line)
            except Exception: continue
            taha.append(e)
    def agg(xs, key):
        v = [x[key] for x in xs if key in x and x[key] is not None]
        return (round(st.mean(v), 2), round(st.median(v), 2)) if v else None
    sg = [x for x in sage if "d" in x]
    res = dict(sage_n=len(sg), sage_depth=agg(sg, "d"), sage_nodes=agg(sg, "n"), sage_ms=agg(sg, "t"), sage_tb=sum(1 for x in sage if x.get("tb")),
               sage_stop=sum(x["stop"] for x in sg), sage_nps=round(sum(x["n"] for x in sg) / max(1, sum(x["t"] for x in sg)) * 1000),
               taha_n=len(taha), taha_depth=agg(taha, "depth"), taha_nodes=agg(taha, "nodes"), taha_ms=agg(taha, "ms"),
               taha_aborted=sum(1 for x in taha if x.get("aborted")), taha_partial=sum(1 for x in taha if x.get("partial")),
               taha_fallback=sum(1 for x in taha if x.get("fallback_count")),
               taha_nps=round(sum(x["nodes"] + x.get("qnodes", 0) for x in taha) / max(1, sum(x["ms"] for x in taha)) * 1000),
               taha_nps_main_only=round(sum(x["nodes"] for x in taha) / max(1, sum(x["ms"] for x in taha)) * 1000))
    # taha by own-move number bins
    bins = collections.defaultdict(list)
    for x in taha:
        t = x["turn"]; b = "1-10" if t <= 10 else "11-25" if t <= 25 else "26-50" if t <= 50 else "51+"
        bins[b].append(x)
    res["taha_by_turn"] = {b: dict(n=len(v), depth=agg(v, "depth"), ms=agg(v, "ms"), nodes=agg(v, "nodes")) for b, v in sorted(bins.items())}
    # sage depth histogram
    res["sage_depth_hist"] = dict(sorted(collections.Counter(x["d"] for x in sg).items()))
    res["taha_depth_hist"] = dict(sorted(collections.Counter(x["depth"] for x in taha).items()))
    out[tag] = res
json.dump(out, open(os.path.expanduser("~/analysis/logstats.json"), "w"), indent=1)
for k, v in out.items(): print(k, json.dumps(v)[:1500])
