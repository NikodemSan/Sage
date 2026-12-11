from mkpatch import make
make('nodelimit', [('zsearch.py', """    sinfo[SI_CHECK] += 1
    if (sinfo[SI_CHECK] & 255) == 0:""", """    sinfo[SI_CHECK] += 1
    if tinfo[1] > 0 and sinfo[SI_NODES] >= tinfo[1]:
        sinfo[SI_STOP] = 1
    if (sinfo[SI_CHECK] & 255) == 0:""")])
