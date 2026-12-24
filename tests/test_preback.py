"""Trace actual commands in both directions, including interruptions before card 1."""
from test_drive import Storage, Memory, DryBoard, Control
from dealer import SEQUENTIAL, RETURN, SPREAD
from profiles import values


class Trace(DryBoard):
    def __init__(self):
        self.log=[]
        self.now=0

    def brake(self):
        super().brake()
        self.log.append((self.now,0))

    def drive(self,side,speed):
        super().drive(side,speed)
        self.log.append((self.now,speed))


def simulate(op='start',command=None,when='preback',**options):
    cfg=dict(SEATS=[15,60,105,150],CARDS_EACH=27,FEED_MS=400,BACK_MS=100,
             BACK_SPEED=77,BRAKE_MS=100,FINAL_FEED=1,HOLD_MS=300,
             CURVE=[[1,400,0],[2,320,0],[44,280,0],[80,300,0],[100,310,0]])
    cfg.update(options)
    mem=Storage(Memory(s3_button=0))
    mem.save(cfg)
    hw=Trace()
    app=Control(mem,hw,lambda a,b:a-b,True)
    d=app.dealer
    def act(cmd):
        app.act(dict(op=cmd,id='test',seat=0,count=3,params=values(app.saved),
                     serial=app.serial,rev=app.revision),hw.now)
    act(op)
    fired=False
    for ms in range(250000):
        hw.now=ms
        app.tick(ms)
        if d.phase in ('prefeed','preback','pregap'):
            assert d.count==0 and not any(d.tallies) and not d.moving
        if command and not fired and d.phase==when and ms-d.since==40:
            act(command)
            fired=True
            assert not hw.active and not d.count
        if d.state=='paused':
            act('resume')
        if d.state=='idle':break
    assert not command or fired
    assert d.state=='idle' and not hw.active
    if op=='start' and command not in ('stop','abort'):
        assert d.count==d.target==app.saved.total()
        assert d.position==app.saved.PARK
    return [(t,s,hw.log[i+1][0]-t) for i,(t,s) in enumerate(hw.log) if s],ms



def verify():
    from test_drive import reject
    from profiles import checksum
    import json
    for final in (0,1):
        on,t=simulate(FINAL_FEED=final)
        off,u=simulate(FINAL_FEED=final,FIRST_FEED=0)
        assert [r[1:] for r in on[:3]]==[(-100,150),(77,100),(-100,400)]
        assert on[1][0]-on[0][0]==150 and on[2][0]-on[0][0]==350
        assert t-u==350 and [(a-350,b,c) for a,b,c in on[2:]]==off
        assert len(on)==217+4*final and on[-1][1:]==(-100,620 if final else 310)
    for mode in (SEQUENTIAL, RETURN, SPREAD):
        for back in (0,55,115,280):
            trace,_=simulate(DEAL_MODE=mode,EXTRA_FIRST=2,LEAD_PCT=200,ROUND_BACK=1,
                             BACK_MS=back,CARDS_EACH=2,BRAKE_MS=500)
            assert [r[1:] for r in trace[:3]]==[(-100,150),(77,100),(-100,400)]
            assert sum(s<0 for _,s,_ in trace)==13
            assert trace[2][0]-trace[0][0]==350
            if back:
                assert trace[3][1:]==(77,back)
    for state in ('prefeed','preback','pregap'):
        for cmd in ('pause','stop','abort'):
            trace,_=simulate(SEATS=[15],CARDS_EACH=1,FINAL_FEED=0,command=cmd,when=state)
            assert all(s!=-100 or t<400 or cmd=='pause' for _,s,t in trace)
            if cmd=='pause':
                assert sum(t for _,s,t in trace if s<0)==550
                assert sum(t for _,s,t in trace if s>0)==100
                assert trace[-1][1:]==(-100,400)
    for op in ('probe','one','batch','shuffle'):
        assert simulate(op)==simulate(op,FIRST_FEED=0)
    db=Memory(s3_button=0)
    store=Storage(db)
    assert store.load().FIRST_FEED==1
    store.save(dict(FIRST_FEED=0,SEQ_OFFSET=-5,FEED_MS=318))
    assert Storage(db).load().FIRST_FEED==0
    v,seq,data=json.loads(db['config_a'][8:])
    del data['presets']['4'][17:]
    raw=json.dumps([v,seq,data]).encode()
    db['config_a']=checksum(raw)+raw
    cfg=Storage(db).load()
    assert cfg.FIRST_FEED==1 and cfg.SEQ_OFFSET==-5 and cfg.FEED_MS==318
    for bad in (-1,2,True,1.0,'1'):
        reject(lambda:store.save(dict(FIRST_FEED=bad)))
    for bad in (-10.5,10.5,0.1):
        reject(lambda:store.save(dict(SEQ_OFFSET=bad)))
    for a,d in [([15,25],10),([15,21],10),([15,9],-10),([175,55],5.5),([5,55],-5.5)]:
        reject(lambda:store.save(dict(PARK=a[0],SEATS=a,SEQ_OFFSET=d)))
    for delta in (10,-10,.5,-.5,0):
        store.save(dict(SEQ_OFFSET=delta,CARDS_EACH=2,LEAD_PCT=0))
        app=Control(Storage(db),DryBoard(),lambda a,b:a-b,True)
        app.begin(False,0)
        d=app.dealer
        poses=[]
        for t in range(30000):
            prev=d.phase
            app.tick(t)
            if d.phase=='feed' and prev!='feed':poses.append(d.position)
            if d.state=='idle':break
        assert poses==[15+delta/2,60,105,150,15+delta,60,105,150]
        assert d.position==15 and not app.hw.active
    print('PASS prime timing, migration, interrupts, modes, offset travel and seat collisions')


if __name__=='__main__':
    verify()
