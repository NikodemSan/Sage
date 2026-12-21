"""Join the first persistent mistakes to last-pass reply records and actual moves."""
from games import R,D,read,sha,emit
from collections import Counter
import csv,chess
def quiet(board,move):
    m=chess.Move.from_uci(move)
    assert m in board.legal_moves
    return not (board.gives_check(m) or board.is_capture(m) or m.promotion)
def main():
    p=D/'net4-product-paths'
    assert sha(p/'evidence-sha256.json')=='2ea6261aacc209a76191dc2bb51043335062f72c19e65f633fb83f1acdc544d7'
    assert sha(p/'last-pass.tsv')==read(p/'evidence-sha256.json')['last-pass.tsv']=='55bb75bd804a8c62bf3374c1d81e91dbaa8e18eef396f9074e2fd08ffa7d70cd'
    assert sha(R/'flags.json')=='35f04c0821b0f13bff1eba098d51fd31801f71796b834b470fa561ca6f620f92'
    flags={(f['game'],f['ply']):f for f in read(R/'flags.json')}
    rows=[]
    with (p/'last-pass.tsv').open() as f:
        for w in csv.DictReader(f,delimiter='\t'):
            if w['group']=='control':continue
            ix=int(w['game']),int(w['ply'])
            z=flags[ix]
            assert z['pc']==int(w['pieces']) and z['replay']==w['group']
            assert z['played']==w['played'] and z['choice']==w['alt'] and z['hi']['reply']==w['played_reply']
            b=chess.Board(w['fen'])
            entry=dict(game=ix[0],ply=ix[1],pc=z['pc'],actual=z['actual'],points=z['points'],
                 played=w['played'],alt=w['alt'],teacher=w['played_reply'],sage=w['played_best'],
                 stage=w['played_seen'],matched=z['reply'],predicted=w['played_best']==w['played_reply'],
                 altQuiet=quiet(b,w['alt']),playedQuiet=quiet(b,w['played']),status=w['group'])
            b.push_uci(w['played'])
            entry['replyQuiet']=quiet(b,w['played_reply'])
            if z['actual']:assert chess.Move.from_uci(z['actual']) in b.legal_moves
            rows.append(entry)
    assert len(rows)==64
    def tab(seq):
        return dict(n=len(seq),mode=dict(Counter(x['stage'] for x in seq)),
            predicted=sum(x['predicted'] for x in seq),actual=sum(x['matched'] for x in seq),
            quietAlt=sum(x['altQuiet'] for x in seq),quietReply=sum(x['replyQuiet'] for x in seq),
            bothQuiet=sum(x['altQuiet'] and x['playedQuiet'] for x in seq),
            missedQuiet=sum(x['replyQuiet'] and not x['predicted'] for x in seq),
            exactActual=sum(x['sage']==x['actual'] for x in seq),game_ids=[x['game'] for x in seq])
    per=[x for x in rows if x['status']=='persistent']
    filt=[x for x in per if x['pc']>=21 and x['points']<1]
    assert len(filt)==30
    summary={'persistent':tab(per),'crowded_nonwins':tab(filt)}
    for k,test in [('confirmed',lambda x:x['matched']),('different',lambda x:not x['matched']),
       ('confirmed_unpredicted',lambda x:x['matched'] and not x['predicted']),
       ('confirmed_predicted',lambda x:x['matched'] and x['predicted'])]:
        summary[k]=tab([x for x in filt if test(x)])
    emit('reply.json',dict(rows=rows,summary=summary))
    for k,v in summary.items():print(k,{s:j for s,j in v.items() if s!='game_ids'})
if __name__=='__main__':main()
