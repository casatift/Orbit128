"""Round-end reverse timing and persistence without hardware."""
from test_drive import Memory, Storage, DryBoard, Control, reject
from profiles import values
from dealer import SEQUENTIAL, RETURN, SPREAD


def run(n=4, rounds=3, mode=SEQUENTIAL, extra=0, on=1, op='start', pause=False, **kw):
    store=Storage(Memory(s3_button=0))
    cfg=dict(SEATS=[15+round(i*360/n)/2 for i in range(n)], CARDS_EACH=rounds,
             EXTRA_FIRST=extra, DEAL_MODE=mode, BACK_MS=95, FEED_MS=260, ROUND_BACK=on,
             HOLD_MS=300, BRAKE_MS=60)
    cfg.update(kw)
    store.save(cfg)
    app=Control(store,DryBoard(),lambda a,b:a-b,True)
    d=app.dealer
    def act(cmd,t):
        app.act(dict(id='test',op=cmd,rev=app.revision,serial=app.serial,
                     seat=0,count=5,params=values(app.saved)),t)
    act(op,0)
    times=[]
    for t in range(300000):
        prev=d.phase
        app.tick(t)
        if d.phase=='feed' and prev!='feed':
            times.append((t,d.delay,d.reverse_ms))
            if pause and len(times)==n+extra:act('pause',t)
        if d.phase=='paused':act('resume',t)
        if d.phase=='idle':break
    assert d.state=='idle' and not app.hw.active
    assert app.saved.ROUND_BACK==on
    return t,times


def verify():
    for n in range(1,7):
        for mode in (SEQUENTIAL,RETURN,SPREAD):
            data=run(n,mode=mode,extra=3,pause=True)[1]
            assert [b for _,_,b in data]==[95]*3+([95]*(n-1)+[143])*2+[95]*(n-1)+[0]
    for op in ('one','batch','probe','shuffle'):
        assert all(b==95 for _,_,b in run(op=op)[1])
    for ms,expected in [(0,0),(1,2),(100,150),(1000,1500)]:
        assert run(BACK_MS=ms)[1][3][2]==expected
        assert run(BACK_MS=ms)[1][-1][2]==0
    data=run(BACK_MS=100,CURVE=[[1,260,0],[5,240,1]])[1]
    assert [data[k][2] for k in (3,7,11)]==[200,150,0]
    kw=dict(rounds=27)
    a,x=run(on=0,**kw)
    b,y=run(**kw)
    assert a==b and len(x)==len(y)==108 and all(i[:2]==j[:2] for i,j in zip(x,y))
    assert [i+1 for i,(u,v) in enumerate(zip(x,y)) if u[2]!=v[2]]==list(range(4,108,4))
    print('PASS 108 cards, 26 longer reverses, duration off/on',a,b)
    mem=Memory(s3_button=0)
    app=Control(Storage(mem),DryBoard(),lambda a,b:a-b)
    assert app.saved.ROUND_BACK==0
    for bad in (True,1.0,2,-1,'1'):
        reject(lambda: Storage(mem).save(dict(ROUND_BACK=bad)))
    for flag in (1,0):
        result=app.act(dict(id='test',op='save',serial=app.serial,rev=app.revision,
                            cfg=dict(ROUND_BACK=flag)),0)
        assert result['cfg']['ROUND_BACK']==Storage(mem).load().ROUND_BACK==flag
        assert not app.live
    print('PASS round boundaries, extras, modes, tests, priority, persistence')


if __name__=='__main__':
    verify()
