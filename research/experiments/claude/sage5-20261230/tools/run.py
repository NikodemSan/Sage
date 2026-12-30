#!/usr/bin/env python3
"""Paired match or SPRT between two players in ~/Sage-lab/players (or taha, sf:ELO).
run.py A B --tc 10+0.1 --games 600 -c 8 --tag name [--sprt e0 e1] [--seed n]"""
import argparse,os,re,json,subprocess,time,pathlib
L=pathlib.Path(__file__).resolve().parent; T=pathlib.Path.home()/'Sage/testing'
def eng(s,env=None):
    if s.startswith('sf'):
        a=['-engine',f'name={s.replace(":","")}','cmd=/opt/homebrew/bin/stockfish','proto=uci','option.Threads=1','option.Hash=64']
        return a+(['option.UCI_LimitStrength=true',f'option.UCI_Elo={s.split(":")[1]}'] if ':' in s else [])
    d=T/'opponents/taha_v9' if s=='taha' else L/'players'/s
    assert d.is_dir(),d
    return ['-engine',f'name={s}','cmd=/Library/Frameworks/Python.framework/Versions/3.12/bin/python3',f'args={L}/uci.py {d}','proto=uci']
p=argparse.ArgumentParser(); p.add_argument('a'); p.add_argument('b'); p.add_argument('--tc',default='10+0.1'); p.add_argument('--games',type=int,default=600)
p.add_argument('-c',type=int,default=8); p.add_argument('--tag'); p.add_argument('--sprt',nargs=2,type=float); p.add_argument('--seed',type=int,default=1); x=p.parse_args()
tag=x.tag or f'{x.a}-{x.b}'; r=L/'runs'/tag; r.mkdir(parents=True,exist_ok=False)
(r/'meta.json').write_text(json.dumps(dict(vars(x),tag=tag,start=time.time())))
c=[str(T/'fastchess'),*eng(x.a),*eng(x.b),'-each',f'tc={x.tc}','-rounds',str(x.games//2),'-games','2','-repeat','-concurrency',str(x.c),
 '-openings',f'file={T}/books/UHO_Lichess_4852_v1.epd','format=epd','order=random','-srand',str(x.seed),'-pgnout',f'file={r}/games.pgn','-maxmoves','200',
 '-draw','movenumber=40','movecount=8','score=10','-resign','movecount=5','score=800','-recover','-autosaveinterval','0','-ratinginterval','10','-startup-ms','120000']
if x.sprt: c+=['-sprt',f'elo0={x.sprt[0]}',f'elo1={x.sprt[1]}','alpha=0.05','beta=0.05','model=normalized']
with open(r/'log.txt','w') as f: code=subprocess.call(c,stdout=f,stderr=subprocess.STDOUT,cwd=r)
m=json.loads((r/'meta.json').read_text()); m.update(end=time.time(),code=code); (r/'meta.json').write_text(json.dumps(m))
print('\n'.join((r/'log.txt').read_text(errors='replace').splitlines()[-14:]))
