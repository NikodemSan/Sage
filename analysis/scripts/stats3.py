import json, collections, statistics as st
G = json.load(open("pass1.json"))
lost = [g for g in G if g["sage_score"]==0]
def sp(m): return m["before"]
c = collections.Counter(); losses=[]; plies=[]
start = []
for g in lost:
    mv = g["moves"]
    s0 = mv[0]["before"] if mv[0]["sage"] else -mv[0]["before"]
    start.append(s0)
    if s0 <= -100: c["start<=-100"] += 1; continue
    cross = None
    for m in mv:
        if m["sage"] and m["after"] <= -100: cross = m; break
    if cross is None: c["no_cross"] += 1; continue
    # eval before crossing in last sage move
    c["cross_loss>=100" if cross["loss"]>=100 else "cross_loss 50-99" if cross["loss"]>=50 else "cross_loss<50"] += 1
    losses.append(cross["loss"]); plies.append(cross["ply"])
print(len(lost), c)
print("start eval stats lost", st.mean(start), "share <=-100", sum(1 for s in start if s<=-100)/len(start), "<=-50", sum(1 for s in start if s<=-50)/len(start))
allstart=[]
for g in G:
    mv=g["moves"]; allstart.append((mv[0]["before"] if mv[0]["sage"] else -mv[0]["before"], g["sage_score"]))
for lo,hi in [(-999,-100),(-100,-50),(-50,0),(0,50),(50,100),(100,999)]:
    v=[s for e,s in allstart if lo<=e<hi]
    print(lo,hi,len(v), round(st.mean(v),3))
# expected from taha pov: nothing. Also eval swing after book: trajectory from start to ply 20 etc
print("crossing ply median", st.median(plies))
