"""One-time adaptation from codex/search-push at 14c86e3. Output scripts committed beside this file."""
from pathlib import Path
import sys
src=Path(sys.argv[1])
def save(name,s):
    Path(name).write_text(s.strip()+'\n',encoding='utf8',newline='\n')
game=(src/'game.py').read_text('utf8')
save('game.py',game[:game.index('def init(')] + game[game.index('def play('):game.index('def pair(')])
s=(src/'report.py').read_text('utf8').replace('from changes import NAMES\nimport run','')
s=s[:s.index('def screen():')]+s[s.index('def confirmation():'):s.index('if __name__')]
save('report.py',s+'''if __name__ == "__main__":
    result=confirmation()
    (HERE/"confirm"/"result.json").write_text(json.dumps(result,indent=2)+chr(10),newline=chr(10))''')
s=(src/'confirm.py').read_text('utf8').replace('import changes','import candidate_build')
s=s.replace('3000, 25','2000, 20').replace('31122653','6503').replace('HERE/"screen"/"result.json"','HERE/"chosen.json"').replace('["screen"]','["match"]').replace('range(25)','range(50)').replace('300+12*k, 312+12*k','12*k, 12+12*k').replace('openings[i]["fen"]','openings[i]')
s=s.replace('    assert selected["keep"]\n    changes.generate(selected["mask"])','    candidate_build.generate()').replace('mask=selected["mask"]','model=selected').replace('changes.py','candidate_build.py').replace('flags>3','flags>8')
s=s.replace('    ready.wait(timeout=300)','''    if core == CORES[0]:
        rows=[]
        for i,fen in enumerate(json.loads(BOOK.read_bytes())['checks']):
            timings=[None,None]
            for j in (i%2,1-i%2):
                e=game.players[j]
                e.new_game()
                e.sinfo[:]=0
                t=time.perf_counter_ns()
                m,s,d=e.search(fen,1000000,1000000,max_depth=14,allow_rescue=False)
                elapsed=time.perf_counter_ns()-t
                assert chess.Board(fen).parse_uci(m) and not e.last_info['stats']['stop']
                timings[j]=[m,int(s),int(d),int(e.sinfo[0]),elapsed]
            rows.append(timings)
        (HERE/'timing.json').write_text(json.dumps(rows,indent=1)+chr(10),newline=chr(10))
        print('Depth checks',len(rows),flush=True)
    ready.wait(timeout=300)''')
save('confirm.py',s)
