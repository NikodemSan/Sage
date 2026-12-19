from analyse import *
beta=child('beta')
cut=child('stand')>=beta
out={}
for tag,y in [('30k',y1),('120k',y2)]:
    ok=inside(y)
    same=ok&cut.all(axis=1)&(d(beta)==0)
    wrongside=(d(x['512'])*d(y)<0)
    out[tag]=dict(n=int(ok.sum()),bothCutSameBeta=int(same.sum()),wrong=int((wrongside&ok).sum()),wrongBoth=int((wrongside&same).sum()),ofWrongBothSFagrees=int((wrongside&same&(y>=beta).all(axis=1)).sum()))
    print(tag,out[tag])
# Exploratory local threshold agreement with deeper labels. Neither confirms parent/root value.
both=inside(y1)&inside(y2)
same=both&cut.all(axis=1)&(d(beta)==0)
consensus=(y1>=beta)&(y2>=beta)
wrongside=d(x['512'])*d(y2)<0
out['both']=dict(bothCut=int(same.sum()),wrongBoth=int((same&wrongside).sum()),confirmedBoth=int((same&wrongside&consensus.all(axis=1)).sum()),
    materiallyBelow=int((same&wrongside&((y1<=beta-50)&(y2<=beta-50)).any(axis=1)).sum()))
print(out['both'])
(R/'windows.json').write_text(json.dumps(out,indent=2))
