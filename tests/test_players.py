"""CPU-only tests for 1-6 players, fixed scaling and old NVS layouts."""
import json
from test_drive import Storage, Memory, Control, DryBoard, reject
from profiles import checksum, values
from dealer import RETURN, SEQUENTIAL, SPREAD


def seats(n):
    return [15+round(i*360/n)/2 for i in range(n)]


def command(app, op, **params):
    return app.act(dict(op=op,id='local',rev=app.revision,serial=app.serial,**params),0)


def simulated(n, cards, op='start', mode=SEQUENTIAL, **params):
    store = Storage(Memory(s3_button=0))
    store.save(dict(SEATS=seats(n),CARDS_EACH=cards,DEAL_MODE=mode))
    app = Control(store,DryBoard(),lambda a,b:a-b,True)
    command(app,op,**params)
    d = app.dealer
    speed, ramp = (72,375) if n>4 else (90,300)
    assert (d.cfg.turn_dps, d.cfg.accel_ms, d.cfg.decel_ms)==(speed,ramp,ramp)
    returning = 135 if n>4 else 150
    assert d.cfg.return_dps == (speed if op=='shuffle' else returning)
    return_peak = 0
    fast = False
    peak = 0
    for t in range(500000):
        app.tick(t)
        if d.state=='idle': break
        if d.moving:
            rate = abs(d.rate)*1000
            if d.taper:
                assert mode==SEQUENTIAL and op=='start' and rate<=returning+.001
                return_peak=max(return_peak,rate)
                assert abs(d.normal)*1000==speed
                fast=True
            else:
                assert rate<=speed+.001
                peak=max(peak,rate)
            assert d.up<=ramp+.001 and d.down<=ramp+.001
    assert d.state=='idle' and not app.hw.active and d.position==15
    if op=='start':
        assert d.count==cards*n and d.tallies==[cards]*n
        assert fast == (n>1 and cards>1 and mode==SEQUENTIAL)
        if n>1 and mode==SEQUENTIAL:
            assert abs(peak-speed)<.001
            if n>=4 and cards>1:
                assert abs(return_peak-returning)<.001
            print(n,'players',d.count,'cards',round(peak),'deg/s, return',round(return_peak),'deg/s',t,'ms')
    elif op=='shuffle':
        assert d.count==cards*n and max(d.tallies)-min(d.tallies)<=1
    else:
        assert d.count==params.get('count',1)
    assert d.cfg is app.saved


def migrations():
    for n in (7,8,9,10):
        for preset in (False,True):
            mem=Memory()
            Storage(mem).save(dict(HOLD_MS=155,ACCEL_MS=301,FEED_MS=286))
            version,seq,data=json.loads(mem['config_a'][8:])
            presets=data['presets']
            if preset:
                presets['6']=[seats(6),18,2]
            else:
                del presets['6']
            data['SEATS']=[15+i*15 for i in range(n)]
            presets[str(n)]=[data['SEATS'],27,0]+presets['4'][3:]
            del presets['4'][3:]
            raw=json.dumps([version,seq,data]).encode()
            mem['config_a']=checksum(raw)+raw
            store=Storage(mem)
            c=store.load()
            assert list(c.SEATS)==seats(6) and max(map(int,store.presets))==6
            assert (c.HOLD_MS,c.accel_ms,c.FEED_MS)==(155,376.25,286)
            assert c.total()==(110 if preset else 162)
            store.save(dict(CARDS_EACH=3))
            assert len(Storage(mem).load().SEATS)==6


def verify():
    for n in range(1,7):
        simulated(n,{4:27,5:21,6:18}.get(n,2))
    for n in (5,6):
        for mode in (RETURN,SPREAD):
            simulated(n,5,mode=mode)
        simulated(n,3,'shuffle')
        simulated(n,2,'one',seat=n-1)
        simulated(n,2,'batch',seat=n-1,count=3)
    mem=Memory(s3_button=0)
    store=Storage(mem)
    store.save(dict(TURN_DPS=91,ACCEL_MS=301,DECEL_MS=222,RETURN_DPS=141))
    for n in (5,6,5,4,6,4):
        store.save(dict(SEATS=seats(n)))
        c=Storage(mem).load()
        assert (c.turn_dps,c.accel_ms,c.decel_ms)==((72.8,376.25,277.5) if n>4 else (91,301,222))
        assert values(c)['TURN_DPS']==91 and values(c)['RETURN_DPS']==141
        assert c.return_dps==(126.9 if n>4 else 141)
    app=Control(store,DryBoard(),lambda a,b:a-b,True)
    for n in (7,8,9,10):
        reject(lambda:command(app,'save',cfg=dict(SEATS=seats(n))))
    assert len(store.load().SEATS)==4
    command(app,'test',players=6,axis='S1',angle=90,params={})
    assert abs(app.dealer.rate-.0728)<.00001 and app.dealer.up==376.25
    for n in (5,6):
        for base, active in ((79,False),(80,False),(81,True)):
            store.save(dict(SEATS=seats(n),TURN_DPS=90,RETURN_DPS=base,SEQ_OFFSET=-4))
            d=Control(store,DryBoard(),lambda a,b:a-b,True).dealer
            d.position=d.cfg.SEATS[-1]
            d.move(15,0,wrap=True)
            assert d.goal==(11 if active else 15)
            assert d.return_delay==(50 if active else 0)
            assert bool(d.taper)==active
    migrations()
    print('PASS 1-6, modes, fast return, saved custom ramps, test, limits and legacy profiles')


if __name__=='__main__':
    verify()
