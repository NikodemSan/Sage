# Secondary sensitivity, decided after examining the calibration slope.
from pathlib import Path
s=Path('fit.py').read_text().replace('rows=rows[abs(rows[:,32]*.32)<=400]','rows=rows.copy()')
s=s.replace('y=(a[:,32]*.32-v[:,0]).clip(-300,300)','''sig=lambda u:1/(1+np.exp(-u/400))
        prob=sig(v[:,0])
        target=.95*sig(.32*a[:,32])+.05*((a[:,35]>>8)+1)*.5
        jac=4*prob*(1-prob)
        y=1600*(target-prob)
        x*=jac[:,None]''')
s+=Path('score.py').read_text()
exec(s.replace('stats.npz','orig-stats.npz').replace('probes.npz','orig-probes.npz').replace('metrics.json','orig-metrics.json'))

