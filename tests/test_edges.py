"""Segment timing, 2.1.65 migration and final card motor sequence without hardware."""
import json
from test_drive import Memory, Control, DryBoard, Storage, reject
from profiles import checksum, values
from dealer import RETURN,SPREAD


def run(op='start', interrupt=None, phase='feed', **opts):
    cfg=dict(FEED_MS=285,CURVE=[[1,285,0],[49,265,0]],BACK_MS=90,BRAKE_MS=100,
             FINAL_FEED=1,HOLD_MS=300,SEATS=[15,60,105,150],CARDS_EACH=27)
    cfg.update(opts)
    store=Storage(Memory(s3_button=0))
    store.save(cfg)
    app=Control(store,DryBoard(),lambda a,b:a-b,True)
    d=app.dealer
    def act(k,t):
        return app.act(dict(id='test',op=k,rev=app.revision,serial=app.serial,
                            seat=0,count=5,params=values(app.saved)),t)
    act(op,0)
    fired=False
    feeds=[]
    motions=[]
    for t in range(250000):
        prev=d.phase
        app.tick(t)
        if d.final_pass:
            assert not d.moving and d.count==d.target-1
            assert d.position==d.cfg.SEATS[d.order[d.count%len(d.order)]]
            if prev!=d.phase:
                motions.append((d.phase,d.delay))
            if interrupt and not fired and d.phase==phase:
                act(interrupt,t)
                fired=True
                if interrupt=='abort':
                    assert not d.final_pass and not app.hw.active and d.state=='idle'
        if d.phase=='feed' and prev!='feed':
            feeds.append(d.delay)
        if d.state=='idle':break
    assert not interrupt or fired
    assert d.state=='idle' and not app.hw.active and not d.final_pass
    if op=='start' and interrupt not in ('stop','abort'):
        assert d.count==d.target==app.saved.total() and d.position==d.cfg.PARK
        assert d.tallies==[cfg['CARDS_EACH']+int(i==0)*cfg.get('EXTRA_FIRST',0)
                           for i in range(len(cfg['SEATS']))]
    return feeds,motions,t


def verify():
    expected=[('feed',530),('coast',100),('reverse',90),('refeed',50)]*2+[('feed',530)]
    feeds,actions,duration=run()
    assert feeds==[285]*48+[265]*59+[530]*3 and actions==expected
    plain,_,baseline=run(FINAL_FEED=0)
    assert plain==[285]*48+[265]*60
    print('PASS 108 cards, duration disabled/enabled',baseline,duration,actions)
    for op in ('one','batch','probe','shuffle'):
        assert run(op)[1]==[]
    for mode in (0,RETURN,SPREAD):
        assert run(CARDS_EACH=2,EXTRA_FIRST=1,DEAL_MODE=mode,LEAD_PCT=200)[0]==[285]*8+[570]*3
    assert run(SEATS=[15],CARDS_EACH=1,BACK_MS=0)[1]==[('feed',570),('refeed',50)]*2+[('feed',570)]
    assert run(CARDS_EACH=1,CURVE=[[1,285,2],[7,265,0]],ROUND_BACK=1)[1]==[
        ('feed',550),('coast',100),('reverse',135),('refeed',50)]*2+[('feed',550)]
    for phase in ('feed','coast','reverse','refeed'):
        for op in ('stop','pause','abort'):
            _,m,_=run(CARDS_EACH=1,interrupt=op,phase=phase)
            assert sum(k=='feed' for k,v in m)==(1 if op=='abort' else 3)
    mem=Memory(s3_button=0)
    store=Storage(mem)
    store.save(dict(FEED_MS=285,BACK_MS=90,CURVE=[[1,285,0],[49,265,0]],ROUND_BACK=1))
    ver,seq,data=json.loads(mem['config_a'][8:])
    tail=data['presets']['4']
    del tail[16:]
    tail[3:5]=[10,30]
    tail[13:15]=[70,100]
    raw=json.dumps([ver,seq,data]).encode()
    mem['config_a']=checksum(raw)+raw
    app=Control(Storage(mem),DryBoard(),lambda x,y:x-y)
    assert app.saved.FINAL_FEED==0 and app.saved.ROUND_BACK==1
    assert not any(k.startswith('EDGE_') for k in values(app.saved))
    for bad in (-1,2,True,1.5):
        reject(lambda:store.save(dict(FINAL_FEED=bad)))
    for on in (1,0):
        result=app.act(dict(op='save',id='test',cfg=dict(FINAL_FEED=on),
                            serial=app.serial,rev=app.revision),0)
        cfg=Storage(mem).load()
        assert result['cfg']['FINAL_FEED']==cfg.FINAL_FEED==on
        assert cfg.CURVE==((1,285,0),(49,265,0)) and cfg.ROUND_BACK==1
    assert len(store.save(dict(CURVE=[[i+1,285+i,0] for i in range(32)])).CURVE)==32
    print('PASS short games, interruptions, modes, reverse off, curves and migration')


if __name__=='__main__':
    verify()
