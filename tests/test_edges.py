"""Independent first/last timing, device API and profile migration without hardware."""
import json
from test_drive import Memory, Control, DryBoard, Storage, reject
from profiles import checksum, values

keys = ('EDGE_FEED','EDGE_BACK','EDGE_LAST_FEED','EDGE_LAST_BACK')


def simulate(n, op='start', pct=(70,35,20,80), back=100, curve=(), extra=0, pause=False):
    store = Storage(Memory(s3_button=0))
    store.save(dict(SEATS=[15], CARDS_EACH=n-extra, EXTRA_FIRST=extra, FEED_MS=300,
                    BACK_MS=back, CURVE=curve, **dict(zip(keys,pct))))
    app = Control(store, DryBoard(), lambda x,y:x-y, True)
    d = app.dealer
    def act(name,t):
        return app.act(dict(id='test',op=name,seat=0,count=n,serial=app.serial,
                            rev=app.revision,params=values(app.saved)),t)
    act(op,0)
    times = []
    prev = None
    for t in range(150000):
        if d.phase=='feed' and prev!='feed':
            times.append((d.delay,d.reverse_ms))
            if pause and len(times)==2:
                act('pause',t)
        prev=d.phase
        app.tick(t)
        if d.state=='paused':
            act('resume',t)
        if d.state=='idle':
            assert not app.hw.active and len(times)==n
            return times
    raise AssertionError(op)


def verify():
    opening=[(300+30*i,100+5*i) for i in range(7,0,-1)]
    for n in (2,3,7,8,9,10,54):
        expected=(opening+[(300,100)]*n)[:n-1]+[(360,180)]
        assert simulate(n)==expected
    for op in ('start','shuffle','batch'):
        assert simulate(10,op)==opening+[(300,100)]*2+[(360,180)]
    assert simulate(10,extra=3,pause=True)==simulate(10)
    assert simulate(1)==[(510,180)]
    for op in ('one','probe'):
        assert simulate(1,op)==[(300,100)]
    assert simulate(2,pct=(0,0,10,20))==[(300,100),(330,120)]
    assert simulate(2,pct=(20,10,0,0))==[(360,110),(300,100)]
    assert simulate(2,back=0)==[(510,0),(360,0)]
    assert simulate(3,curve=[[1,300,0],[2,250,3],[3,220,0]])==[(510,200),(400,130),(264,180)]
    nvs=Memory(s3_button=0)
    store=Storage(nvs)
    store.save(dict(EDGE_FEED=10,EDGE_BACK=30,FEED_MS=265,BACK_MS=100))
    version,seq,data=json.loads(nvs['config_a'][8:])
    del data['presets']['4'][13:]
    raw=json.dumps([version,seq,data]).encode()
    nvs['config_a']=checksum(raw)+raw
    app=Control(Storage(nvs),DryBoard(),lambda x,y:x-y)
    assert [getattr(app.saved,k) for k in keys]==[10,30,10,30]
    d=app.dealer
    for d.count in (0,107):
        d.feed(0)
        assert (d.delay,d.reverse_ms)==(292,130)
    app=Control(Storage(nvs),DryBoard(),lambda x,y:x-y)
    for k in keys:
        for val in (-1,1,9,101,True,10.5):
            reject(lambda: store.save({k:val}))
    update=dict(zip(keys,[20,0,100,40]))
    msg=dict(id='test',op='save',rev=app.revision,serial=app.serial,cfg=update)
    result=app.act(msg,0)
    assert all(result['cfg'][k]==v for k,v in update.items())
    curve=[[1+i*10,265+i,0] for i in range(32)]
    store.save(dict(SEATS=[15,75,135],CURVE=curve))
    cfg=Storage(nvs).load()
    assert len(cfg.CURVE)==32 and all(getattr(cfg,k)==v for k,v in update.items())
    msg['cfg']=values(cfg)
    assert len(json.dumps(msg)) < 1536
    print('PASS independent boosts, short deals, pause, extras, reverse, curves, tests and NVS migration')


if __name__=='__main__':
    verify()
