"""CPU-only return timing and S1 drive tests. No device connection."""
from pathlib import Path
import sys,types,importlib.util
root=Path(__file__).resolve().parents[1]/'firmware'
sys.path.insert(0,str(root))
from control import Control,DryBoard,pile_angles
from profiles import Storage,values
from dealer import SEQUENTIAL, RETURN, SPREAD

class Memory(dict):
    def get_blob(self,key,dest):
        if key not in self: raise OSError(2)
        dest[:len(self[key])]=self[key]
        return len(self[key])
    def get_i32(self,k):
        if k not in self: raise OSError(2)
        return self[k]
    def commit(self): pass
    set_i32=set_blob=dict.__setitem__

def run(hold,mode=SEQUENTIAL,op='start',lead=100,back=90,rounds=27,interrupt=None):
    store=Storage(Memory(s3_button=0))
    store.save(dict(DEAL_MODE=mode,PARK=15,SEATS=[15,60,105,150],CARDS_EACH=rounds,
        HOLD_MS=hold,FEED_MS=265,SPEED=-100,RETURN_DPS=120,TURN_DPS=75,ACCEL_MS=300,
        DECEL_MS=300,SETTLE_MS=200,RETURN_DELAY_MS=100,BRAKE_MS=100,BACK_MS=back,
        LEAD_PCT=lead))
    app=Control(store,DryBoard(),lambda a,b:a-b,True)
    d=app.dealer
    assert d.cfg.HOLD_MS==hold
    def act(cmd,ms=0):
        return app.act(dict(id='test',op=cmd,rev=app.revision,serial=app.serial),ms)
    act(op)
    returning=0
    holds=[]
    feeds=0
    reverses=0
    for ms in range(300000):
        p=d.phase
        wait=d.hold
        if wait and interrupt and not returning:
            act(interrupt,ms)
            returning=1
        app.tick(ms)
        if d.hold:
            assert d.position==150 and d.phase!='feed'
            if not wait: holds.append(ms)
        if wait and not d.hold and d.moving:
            assert ms-holds[-1]>=hold and d.position==150
        if d.phase=='feed' and p!='feed': feeds+=1
        if d.phase in ('preback','reverse') and p!=d.phase: reverses+=1
        if d.state=='paused':
            assert interrupt=='pause' and not app.hw.active and d.count==4
            act('resume',ms)
        if d.state=='idle': break
    assert d.state=='idle' and not app.hw.active
    if interrupt=='stop':
        assert feeds==4 and d.position==150
    else:
        assert feeds==rounds*4 and d.position==15 and d.count==feeds
        assert reverses==((feeds-1 if back else 0)+1)
    if not interrupt:
        n=rounds if mode==SEQUENTIAL and op=='start' and hold else 0
        assert len(holds)==n,(len(holds),n)
    return ms

def reject(f):
    try: f()
    except ValueError: return
    raise AssertionError('expected rejection')

def verify():
    assert pile_angles(5)==(5,35) and pile_angles(15)==(15,45)
    assert pile_angles(145)==(145,175)
    assert pile_angles(4.5) is None and pile_angles(145.5) is None
    a,b=run(0),run(150)
    print('108 cards incl. parking, 0/150 ms',a,b,'additional ms',b-a)
    assert b-a==4050
    for lead in (0,100,200):
        for back in (0,90,1000):
            for hold in (1,150,1000):
                run(hold,lead=lead,back=back,rounds=2)
    for m in (RETURN,SPREAD):run(150,mode=m,rounds=4)
    run(150,op='shuffle',rounds=4)
    for op in ('stop','pause'):run(500,interrupt=op,rounds=2)
    nvs=Memory(s3_button=0)
    store=Storage(nvs)
    for bad in (-1,1001,True,1.5):reject(lambda:store.save(dict(HOLD_MS=bad)))
    store.save(dict(HOLD_MS=823))
    store.remember(112)
    app=Control(store,DryBoard(),lambda x,y:x-y)
    app.allow_arm=True
    def switch(deg):
        return app.act(dict(op='servo',deg=deg,id='test',rev=app.revision,serial=app.serial),0)
    for bad in (0,90,360,270.0,False): reject(lambda:switch(bad))
    assert app.servo==180
    assert switch(270)['servo']==270
    assert not app.live and not hasattr(app.hw,'s1')
    assert Storage(nvs).servo()==270 and Storage(nvs).load().HOLD_MS==823
    assert store.previous_angle(15)==15
    app.live=True
    reject(lambda:switch(180))
    app.live=False
    assert switch(180)['servo']==180
    class PWM:
        def __init__(self,pin,freq,duty_ns):
            assert pin==3 and freq==50
            self.value=duty_ns
        def duty_ns(self,v): self.value=v
        def deinit(self): pass
    class Timer:
        PERIODIC=1
        def __init__(self,n):pass
        def init(self,**kw):pass
        def deinit(self):pass
    class Motors:
        def motors_period_cb(self):pass
        def stop(self,n):pass
    sys.modules['motors']=types.SimpleNamespace(PERIOD=20,MotorsController=Motors)
    sys.modules['machine']=types.SimpleNamespace(PWM=PWM,Timer=Timer,Pin=lambda pin:pin)
    import board
    for deg in (180,270):
        switch(deg)
        app.arm(0)
        assert app.hw.s1.value==board.pulse(15,deg)
        for x in range(351):
            angle=x/2
            app.hw.turn(angle)
            pwm=app.hw.s1.value
            assert 500000<=pwm<=2500000
            if deg==180:assert pwm==round(500000+2000000*angle/180)
            rotation=((pwm-500000)*deg/2000000-deg/2)*(2 if deg==180 else 1.5)
            assert abs(rotation-2*(angle-90))<0.001
        for park in (5,15,130.5,145):
            a,b=pile_angles(park)
            delta=(board.pulse(b,deg)-board.pulse(a,deg))*deg/2000000
            assert abs(delta*(2 if deg==180 else 1.5)-60)<.001
        app.hw.standby(False,120)
        assert app.hw.s1.value==board.pulse(120,deg)
        app.live=False
    print('PASS holds, cancellation, S1 persistence, lock, mapping and wake')
if __name__=='__main__':verify()
