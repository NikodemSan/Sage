from base import *
A=R.parent/'net4-order-audit'
def generate():
    src=(A/'engines/audit/zsearch.py').read_text(encoding='utf8')
    src=edit(src,'    sinfo[SI_CHECK] += 1','''    if len(sinfo) == 32 and sinfo[SI_NODES] > sinfo[12]:
        sinfo[SI_STOP] = 1
        sinfo[SI_NODES] -= 1
        return
    sinfo[SI_CHECK] += 1''')
    start=src.index('    audit = len(sinfo)')
    end=src.index('    alpha_orig = alpha',start)
    src=src[:start]+'''    entry = sinfo[SI_NODES]
    obs = 0
    event = False
    if not is_root and not pv_node and not incheck and excluded == 0 and 1 <= depth <= 5:
        if len(sinfo)>401000 and entry<=400000:
            obs = sinfo[32+entry]
            if obs and (sinfo[obs] != key or sinfo[obs+1] != depth or sinfo[obs+2] != beta or sinfo[obs+3] != ply):
                obs = 0
            if obs:
                sinfo[obs+4] += 1
                sinfo[obs+5] = cut_node
        if len(sinfo)==32 and sinfo[13]==entry and sinfo[14]==key and sinfo[15]==ply and sinfo[16]==depth and sinfo[17]==beta:
            event = True
''' +src[end:]
    a=src.index('        if audit and quiet0')
    b=src.index('            elif depth <= 8 and move_score',a)
    src=src[:a]+(R/'slot.txt').read_text()+'\n        if not is_root and legal > 0 and best > -MATE_BOUND:\n            if is_quiet:\n                if why and not intervene:\n                    continue\n'+src[b:]
    src=edit(src,'''        if is_quiet and m != tt_move:
            nq += 1''','')
    src=edit(src,'        # PVS with LMR.', '''        if trace:
            sinfo[trace+10] = red
        if intervene:
            sinfo[22] = red
            red = 0
        # PVS with LMR.''')
    src=edit(src,'            if sinfo[SI_STOP] or score <= alpha:', '''            if trace:
                if stage == 0:
                    sinfo[trace+11] = score-beta
                sinfo[trace+12] = score-beta
                sinfo[trace+13] = stage
                sinfo[trace+14] = sinfo[SI_NODES]-root_n0
            if intervene:
                sinfo[23] = score-beta
                sinfo[24] = sinfo[SI_NODES]-root_n0
                sinfo[25] = 1-sinfo[SI_STOP]
            if sinfo[SI_STOP] or score <= alpha:''')
    a=src.index('                    before = root_n0')
    b=src.index('                    bonus = min',a)
    src=src[:a]+src[b:]
    a=src.index('    if audit:')
    b=src.index('    if legal == 0:',a)
    src=src[:a]+'''    if obs:
        sinfo[obs+6] = best-beta
        sinfo[obs+7] = legal
        sinfo[obs+8] = sinfo[SI_NODES]
    if event:
        sinfo[26] = best-beta
        sinfo[27] = 1
'''+src[b:]
    return src
if __name__=='__main__':
    plan=read(A/'build.json')
    path=R/'engines'/'audit';path.mkdir(parents=True)
    files={}
    for f,h in plan['engines']['audit'].items():
        src=A/'engines/audit'/f
        assert sha(src)==h
        dst=path/f
        if f=='zsearch.py':dst.write_bytes(generate().encode())
        elif f=='zengine.py':
            s=edit(src.read_text(encoding='utf8'),'        self.sinfo[:] = 0','        self.sinfo[:12] = 0')
            dst.write_bytes(s.encode())
        else:dst.write_bytes(src.read_bytes())
        files[f]=sha(dst)
    plan['engines']['audit']=files
    save(R/'build.json',plan)
