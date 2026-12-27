"""Offline voltage compensation tests against motor commands, storage and web actions."""
import json
from test_drive import Control, Memory, Storage, reject, values
from test_preback import simulate, Trace
from profiles import checksum

curve = [[1,330,0],[8,310,1],[20,310,1],[44,300,1],[77,280,1],[100,290,0]]
base = dict(FEED_MS=330, BACK_MS=115, CURVE=curve, FINAL_FEED=0)


def verify():
    mem=Memory(s3_button=0)
    db=Storage(mem)
    assert db.load().VOLT_PCT==0
    db.save(base)
    # A 2.1.73 active preset ends with FIRST_FEED at index 17.
    ver,seq,data=json.loads(mem['config_a'][8:])
    del data['presets']['4'][18:]
    raw=json.dumps([ver,seq,data]).encode()
    mem['config_a']=checksum(raw)+raw
    app=Control(Storage(mem),Trace(),lambda a,b:a-b,True)
    def act(op, **kw):
        return app.act(dict(id='ui',op=op,serial=app.serial,rev=app.revision,**kw),0)
    old=values(app.saved)
    assert old['VOLT_PCT']==0 and old['BACK_MS']==115
    for bad in (-1,31,0.5,True,'10',None):
        reject(lambda:act('save',cfg=dict(VOLT_PCT=bad)))
        reject(lambda:act('probe',params=dict(old,VOLT_PCT=bad)))
    assert not app.hw.active
    for pct in (10,10,30,0,10):
        assert act('save',cfg=dict(VOLT_PCT=pct))['cfg']==dict(old,VOLT_PCT=pct)
        assert values(Storage(mem).load())==dict(old,VOLT_PCT=pct)
    app.dealer.move(60,0)
    assert app.dealer.lead_ms==363
    app.dealer.move(15,0)
    result=act('probe',params=dict(old,VOLT_PCT=30))
    assert result['duration']==429 and app.dealer.reverse_ms==150
    for t in range(800):
        app.hw.now=t
        app.tick(t)
    assert app.dealer.state=='idle' and not app.hw.active
    assert app.dealer.cfg.VOLT_PCT==10 and Storage(mem).load().VOLT_PCT==10
    for n in (1,2,3,4,5,6,4):
        db.save(dict(SEATS=[15+i*25 for i in range(n)]))
        assert Storage(mem).load().VOLT_PCT==10
    points=[[1,330,0]]+[[i,1000,1] for i in range(456,487)]
    db.save(dict(CURVE=points,VOLT_PCT=30))
    assert len(Storage(mem).load().CURVE)==32
    print('PASS migration, input validation, unsaved test feed, lead, presets, 32 segments')

    original=simulate(**base)
    assert simulate(VOLT_PCT=0,**base)==original
    for pct in (0,1,10,30):
        trace,_=simulate(VOLT_PCT=pct,**base)
        assert len(trace)==217
        def scale(ms):
            return ms+(ms*pct+50)//100
        assert [r[2] for r in trace[:2]]==[scale(150),scale(100)]
        assert trace[2][0]-trace[1][0]-trace[1][2]==100
        for card in range(1,109):
            f=trace[2*card]
            ms=next(m for n,m,_ in reversed(curve) if n<=card)
            assert f[1:]==(-100,scale(ms))
            if card<108:
                r=trace[2*card+1]
                assert r[0]-f[0]-f[2]==100
                assert r[1:]==(77,scale(230 if card in (7,19,43,76) else 115))
        print('PASS 108 cards',pct,'%',trace[2][2],trace[3][2],trace[-1][2],'ms')
    for op in ('one','batch','shuffle','probe'):
        tr,_=simulate(op,VOLT_PCT=10,**base)
        assert [x[2] for x in tr[:2]]==[363,127]
    for phase in ('prefeed','preback','pregap'):
        tr,_=simulate(command='pause',when=phase,VOLT_PCT=30,SEATS=[15],
                      CARDS_EACH=1,**base)
        assert sum(ms for _,s,ms in tr if s<0)==195+429
        assert sum(ms for _,s,ms in tr if s>0)==130
    tr,_=simulate(VOLT_PCT=10,SEATS=[15],CARDS_EACH=3,FIRST_FEED=0,
                  FEED_MS=330,CURVE=[[1,330,2],[3,305,1]],ROUND_BACK=1,BACK_MS=115)
    assert [x[2] for x in tr]==[363,190,350,253,671,190,671,190,671]
    tr,_=simulate(VOLT_PCT=30,SEATS=[15],CARDS_EACH=2,BACK_MS=0,FIRST_FEED=0)
    assert all(speed<0 for _,speed,_ in tr)
    print('PASS tests, shuffle, resume, interpolation, round/full/final boosts and reverse off')


if __name__=='__main__':
    verify()

