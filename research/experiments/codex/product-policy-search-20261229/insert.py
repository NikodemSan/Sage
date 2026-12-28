"""Same policy for both search-state layouts. Preserve the hash and noisy stages."""
def replace(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)

def modify(raw,depth):
    assert depth in (4,5,6)
    s=raw.decode().replace('\r\n','\n')
    s=replace(s,'MATE = 30000','from zpolicy import guide\n\nMATE = 30000')
    s=replace(s,'    lmp_limit = (LMP_BASE',f'''    guided = False
    consult = depth >= {depth} and not incheck and not is_root and excluded == 0
    lmp_limit = (LMP_BASE''')
    s=replace(s,'''        move_score = sc[i]
        sc[i] = SC_SKIPPED''','''        if consult and sc[i] < SC_GOOD_CAP and not (m & (F_CAPTURE | M_PROMO)):
            consult = False
            guided = guide(bd,side,mv,sc,i,n,history,cont,prev_pt,prev2_pt)
            if guided:
                m = pick_next(bd, mv, sc, n, i, sbuf)
        move_score = sc[i]
        sc[i] = SC_SKIPPED''')
    s=replace(s,'''                if move_score >= SC_COUNTER:
                    red -= 1''','''                if guided:
                    red -= (move_score & 1)  # killer or counter
                    red -= ((move_score >> 1) & 3) - 1
                elif move_score >= SC_COUNTER:
                    red -= 1''')
    compile(s,'zsearch.py','exec')
    return s.encode()
