def compare(sets,trial,validation):
    import parity,values
    assert Path(parity.__file__)==r.T20/'parity.py'
    ref=r.OLD/'epoch-4.npz'
    hold=sets['holdout']
    frame=hold['frame'];cut=hold['quiet']
    rows=hold['rows'].reshape(-1,36)
    test=np.array([encode(x['fen']) for x in r.read(r.T20/'test.json')],np.int16)
    witness=r.read(r.OLD/'verified.json')['scores']['product1024']
    assert witness['sha256']==r.BASE and witness['exact']==837
    quiet,hi,lo,eframe,played=teacher()
    Q=values.Q
    quality=dict(np.load(Q/'scores.npz',allow_pickle=False))
    probe=r.read(Q/'probe.json')
    more=np.array([encode(t['fen']) for b in probe for t in b['lines']],np.int16)
    assert len(more)==len(quiet)==3072
    assert np.array_equal(np.concatenate((test,more)),quality['rows'])
    survey=np.concatenate((quiet,more))
    sframe=np.concatenate((eframe,np.array([r['frame'] for r in probe])))
    assert np.all(np.bincount(sframe)==192)
    stored=dict(holdout_frame=frame,archive=rows[:,32],
        sf18_hi=np.concatenate((hi,quality['sf'][:,:,2].ravel())),
        sf18_lo=np.concatenate((lo,quality['sf'][:,:,1].ravel())),sf18_frame=sframe)
    engine={}
    prior=dict(np.load(r.W/'net4-sibling-train/run/comparison.npz',allow_pickle=False))
    for name,weights in [('parent',ref),('trial',trial)]:
        integer=Integer(weights)
        observed=integer.score(test)
        engine[name]=parity.measure(weights,r.T20/'test.json')
        assert engine[name]['exact']==837 and engine[name]['sha256']==r.sha(weights)
        assert abs(np.mean(np.abs(observed-np.array([x['cp'] for x in r.read(r.T20/'test.json')])))
                   -engine[name]['mae'])<1e-9
        assert np.array_equal(observed,np_oracle(integer.z,test))
        stored[name+'_test']=observed
        stored[name+'_teacher']=integer.score(survey)
        stored[name+'_holdout']=integer.score(rows)
        for each,target in [(survey,stored[name+'_teacher']),(rows,stored[name+'_holdout'])]:
            ids=np.linspace(0,len(each)-1,256,dtype=int)
            assert np.array_equal(target[ids],np_oracle(integer.z,each[ids]))
        if name=='parent':
            assert np.array_equal(observed,witness['per_row'])
            assert np.array_equal(stored['parent_teacher'],np.concatenate((played,quality['reference'].ravel())))
            assert np.array_equal(stored['parent_holdout'][:2*cut],prior['parent_holdout'])
        del integer
    assert cut==100418 and len(frame)==123294
    target=stored['archive'].astype(np.int64)
    gap=target[::2]-target[1::2]
    assert ((gap[:cut]<=-10)&(gap[:cut]>=-180)).all() and ((gap[cut:]>=10)&(gap[cut:]<=180)).all()
    summary=dict(engine=engine,validation=validation,archive=values.panels(target,
          stored['parent_holdout'],stored['trial_holdout'],frame,cut))
    assert abs(summary['archive']['quiet']['cost']['parent']-11.611)<.001
    for name,tgt in [('sf18_500k',stored['sf18_hi']),('sf18_120k',stored['sf18_lo'])]:
        summary[name]=values.panels(tgt,stored['parent_teacher'],stored['trial_teacher'],sframe,1536,True)
    assert abs(summary['sf18_500k']['quiet']['mae']['parent']-49.819010416666664)<1e-10
    assert abs(summary['sf18_500k']['continuations']['mae']['parent']-48.4560546875)<1e-10
    tmp=r.OUT/'comparison.partial.npz'
    np.savez(tmp,**stored)
    tmp.replace(r.OUT/'comparison.npz')
    delta=r.OUT/'incremental.partial.json'
    subprocess.run([sys.executable,'-B',str(r.T20/'deltas.py'),str(trial),str(delta)],
                   check=True,cwd=r.OUT)
    info=r.read(delta)
    assert info['weights']==r.sha(trial) and info['compared']['legal']==23859 and info['direct']['queries']==25541
    delta.replace(r.OUT/'incremental.json')
    gate=values.gates(summary['archive'],summary['sf18_500k'],validation,engine)
    return dict(**summary,gate=gate,warrants_games=all(gate.values()))
