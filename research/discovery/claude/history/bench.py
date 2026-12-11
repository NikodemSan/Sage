import sys,time,os
sys.path.insert(0,sys.argv[1]); os.chdir(sys.argv[1])
t=time.perf_counter(); import agent; print("import s",round(time.perf_counter()-t,1))
E=agent.ENGINE
for fen in ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1","rnbqkb1r/pp3ppp/2p2n2/3pp3/2PP4/5N2/PP2PPPP/RNBQKB1R w KQkq e6 0 5","8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"]:
    E.new_game(); t=time.perf_counter(); m,s,d=E.search(fen,3000,3000); dt=time.perf_counter()-t
    print(fen[:25],m,s,"d",d,"nodes",int(E.sinfo[0]),"nps",int(E.sinfo[0]/dt))
