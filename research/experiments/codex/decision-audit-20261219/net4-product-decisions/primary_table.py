from inventory import R,read,sha
import csv,io
def table():
    x=read(R/'verified.json')
    assert sha(R/'decisions.json')==x['sha']
    rows=read(R/'decisions.json')
    targets=read(R/'targets.json')
    buf=io.StringIO()
    w=csv.writer(buf,delimiter='\t',lineterminator='\n')
    w.writerow('round source game_score opening ply first_in_game pieces before_ms elapsed_ms sage_depth sage_nodes sage_cp played alternative gap_cp_320k gap_expected_320k gap_cp_3m gap_expected_3m fen'.split())
    for r in rows:
        if not r['primary']:continue
        k=r['decision'];a=r['first'];b=r['second']
        assert a['strong'] and b['strong'] and r['flag'] and not r['control']
        w.writerow([r['round'],r['source'],r['score'],r['opening'],k['ply'],int(targets[str(r['round'])]['event']==k['ply']),k['pc'],round(k['before_ms'],3),round(k['elapsed_ms'],3),k['depth'],k['nodes'],k['score_cp'],k['move'],r['alt'],a['cp'],a['delta2k']/2000,b['cp'],b['delta2k']/2000,k['fen']])
    s=buf.getvalue()
    assert len(s.splitlines())==1+read(R/'survey-report.json')['total']['primary']
    if (R/'primary.tsv').exists():assert (R/'primary.tsv').read_bytes()==s.encode()
    else:(R/'primary.tsv').write_bytes(s.encode())
if __name__=='__main__':table()
