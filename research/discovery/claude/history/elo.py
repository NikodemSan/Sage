import math
def elo(s): s=min(max(s,1e-4),1-1e-4); return -400*math.log10(1/s-1)
def stats(w,d,l):
    n=w+d+l; s=(w+0.5*d)/n
    var=(w*(1-s)**2+d*(0.5-s)**2+l*s**2)/n
    se=math.sqrt(var/n)
    lo,hi=s-1.96*se,s+1.96*se
    los=0.5*(1+math.erf((w-l)/math.sqrt(2*(w+l)))) if w+l>0 else 0.5
    return n,s,elo(s),elo(lo),elo(hi),los
rows=[
("FINAL twofold-in-tree repetition (vs ER2)",17,17,6),
("FINAL TT 2^22 (vs twofold build)",13,20,7),
("FINAL high-variance bundle (vs prev)",11,20,9),
("FINAL TT 2^23 alone",11,19,10),
("REJ time allocation (more aggressive)",10,20,10),
("REJ improving+SEE prune+history LMR",5,14,21),
("REJ countermove ordering",8,22,10),
("REJ singular ext + multicut",9,15,16),
("REJ aggressive LMR",6,28,6),
("REJ spend 30% more clock @30s+0.25 (38 games as recorded)",4,24,10),
("README R2 (ER2) vs Stage3E",8,28,4),
("ASTRA 150M vs 50M (exp. search)",2,3,1),
("ASTRA ensemble vs 150M",2,2,2),
("ASTRA rejected search exp1",1,4,3),
("ASTRA rejected search exp2",0,5,3),
("ASTRA rejected search exp3",0,3,5),
("ASTRA retained search vs orig 150M",1,7,0),
("ASTRA final API 120+0.5",1,1,0),
("FABLE v1 blend+mopup vs PSQT (2s+0.05)",18,1,5),
]
print(f"{'experiment':62s} {'n':>3s} {'score':>6s} {'Elo':>6s} {'95%CI':>16s} {'LOS':>5s}")
for name,w,d,l in rows:
    n,s,e,lo,hi,los=stats(w,d,l)
    print(f"{name:62s} {n:3d} {s*100:5.1f}% {e:+6.0f} [{lo:+5.0f},{hi:+5.0f}] {los*100:4.0f}%")
# chained cumulative of accepted final-day changes, sum of elo +- combined
acc=[(17,17,6),(13,20,7),(11,20,9)]
tot=0;var=0
for w,d,l in acc:
    n,s,e,lo,hi,los=stats(w,d,l); tot+=e; var+=((hi-lo)/3.92)**2
print("sum accepted final-day Elo",round(tot),"+-",round(1.96*math.sqrt(var)))
# games needed for +-10 elo at draw ratio .45
for dr in (0.4,0.5):
    # per-game sd at s=.5: sqrt((1-dr)/4)
    sd=math.sqrt((1-dr)*0.25); # elo slope at .5: 400/ln10 /(.25) => d elo/ds = 695
    for target in (20,10,5):
        n=(1.96*sd*695/target)**2
        print(f"draw {dr}: games for +-{target} Elo 95% ~ {n:.0f}")
