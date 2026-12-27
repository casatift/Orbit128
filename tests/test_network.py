"""Offline Wi-Fi faults and motor timing. No real sockets or hardware."""
import sys, types, socket, time, gc
from unittest.mock import patch
from test_drive import Memory, Storage, Control, DryBoard, root
sys.modules['network']=types.SimpleNamespace()
sys.modules['machine']=types.SimpleNamespace(reset_cause=lambda:1)
sys.modules['board']=types.SimpleNamespace()
import main, web, loader
loader.folder=str(root)+'/'
time.ticks_diff=lambda a,b:a-b

class Radio:
    online=True
    ack=True
    gateway='192.168.42.1'
    ip='192.168.42.20'
    def __init__(self):
        self.calls=[]
        self.requests=0
        self.opened=0
    def isconnected(self):return self.online
    def ifconfig(self):return self.ip,'255.255.255.0',self.gateway,''
    def status(self,*args):return -55 if args else 1
    def disconnect(self):
        self.calls.append('drop')
        self.online=False
    def connect(self):
        self.calls.append('connect')
        self.online=True
    def socket(self,*args):
        radio=self
        radio.opened+=1
        class Sock:
            def setblocking(self,v):assert not v
            def sendto(self,data,peer):
                assert peer==(radio.gateway,53) and len(data)==17
                radio.requests+=1
                self.tag=data[:2]
            def recvfrom(self,n):
                if not radio.ack:raise OSError(11)
                tag=b'xx' if radio.ack=='wrong' else self.tag
                return tag+b'\x80'+bytes(15),(radio.gateway,53)
            def close(self):radio.opened-=1
        return Sock()

class Board(DryBoard):
    def __init__(self):self.trace=[]
    def drive(self,side,speed):
        super().drive(side,speed)
        self.trace.append((now,speed))
    def brake(self):
        super().brake()
        self.trace.append((now,0))

def run(kind,action=None,count=107,op='batch'):
    global now
    now=0
    radio=Radio()
    storage=Storage(Memory(s3_button=0))
    storage.save(dict(CARDS_EACH=27,SEATS=[15,60,105,150],PARK=15,SETTLE_MS=0,FEED_MS=320,
                      BACK_MS=115,BRAKE_MS=100,CURVE=[[1,320,0],[8,300,1],[20,290,1],[44,270,1],[77,280,1],[100,280,0]]))
    app=Control(storage,Board(),time.ticks_diff,True)
    d=app.dealer
    w=web.Web(app,radio.ip,lambda:now,dict(mode='sta'))
    diag=w.diag=main.Diagnostics(0,radio,kind!='ap')
    def cmd(op,**kw):
        return app.act(dict(op=op,id='x',rev=app.revision,serial=app.serial,**kw),now)
    cmd(op,seat=0,count=count)
    acted=False
    collects=[]
    def collect():
        assert not d.moving and not app.hw.active and not w.busy
        collects.append(now)
    with patch.object(socket,'socket',radio.socket),patch.object(gc,'mem_free',lambda:9000,create=True),patch.object(gc,'collect',collect):
        for now in range(0,240000,3):
            if now%1200==0 and (now<12000 or kind=='healthy'):
                w.last_api=now
                cmd('status')
            if kind in ('silent','healthy','ap') and now>=12000:radio.ack=False
            if kind=='never':radio.ack=False
            if kind=='wrong':radio.ack='wrong'
            if kind=='down' and now>=12000 and not radio.calls:radio.online=False
            if kind=='short':radio.online=not 12000<=now<17000
            if kind=='busy':
                radio.online=False
                w.busy=1
            if action and not acted and d.count>=51 and d.phase=='feed':
                cmd(action)
                acted=True
            if d.state=='paused' and now%3000==0:cmd('resume')
            prev=d.count
            app.tick(now)
            app.checkpoint()
            calls=len(radio.calls)
            main.maintenance(w,now,d.count>prev and d.phase=='turn')
            if calls!=len(radio.calls):
                assert not app.hw.active and not w.busy
                if d.moving:assert d.phase=='turn' and (d.hold or d.written==now)
                assert not app.trial and not app.updating
                if len(radio.calls)==1:assert 21500<=now<38000 or op!='batch'
            assert not app.idle_power(now,w.busy)
            if d.state=='idle':break
    diag.close_check()
    assert not radio.opened
    assert d.state=='idle' and not app.hw.active
    assert d.count==(0 if action=='stop' else count),(kind,d.count)
    if action=='stop':assert sum(v<0 for t,v in app.hw.trace)==52
    if kind in ('down','silent'):
        assert radio.calls[:2]==['drop','connect']
        assert all(v==('connect' if i%2 else 'drop') for i,v in enumerate(radio.calls))
        if kind=='down':assert len(radio.calls)==2
    else:assert not radio.calls,(kind,radio.calls)
    if kind=='ap':assert radio.requests==0
    if kind!='busy' and op=='batch':assert collects
    return app.hw.trace

def guards():
    global now
    now=0
    r=Radio()
    a=Control(Storage(Memory(s3_button=0)),DryBoard(),time.ticks_diff,True)
    w=web.Web(a,r.ip,lambda:now,dict(mode='sta'))
    d=w.diag=main.Diagnostics(0,r,True)
    r.ip='192.168.42.21'
    with patch.object(gc,'mem_free',lambda:24000,create=True),patch.object(socket,'socket',r.socket):
        main.maintenance(w,500,False)
        assert w.host==r.ip
        for key in ('updating','trial','quiet','probe'):
            target=a.dealer if key=='probe' else a
            old=getattr(target,key)
            setattr(target,key,True)
            r.online=False
            for now in range(d.last+500,d.last+20500,500):
                main.maintenance(w,now,False)
            assert not r.calls
            setattr(target,key,old)
        for now in range(d.last+500,d.last+60000,500):
            r.online=False
            main.maintenance(w,now,False)
        assert r.calls==['drop','connect']*3
        assert d.report()['retries']==3

def mesh():
    global now
    now=0
    class MeshRadio(Radio):
        def connect(self,ssid,key,bssid=None):
            assert ssid=='testnet' and key=='localtesting'
            self.calls.append((now,bssid))
            self.online=True
        def active(self,*args):return True
        def scan(self):
            return [(b'testnet',bytes([x])*6,7,p,3,0) for x,p in enumerate([-72,-65,-49,-50,-57])]+[
                    (b'testnet',b'public',6,-15,0,0),(b'other',b'123456',1,-15,3,0)]
    r=MeshRadio()
    pair=['testnet','localtesting']
    nodes={}
    with patch.object(main.network,'STA_IF',0,create=True),patch.object(main.network,'WLAN',lambda i:r,create=True):
        assert main.ranked([pair],nodes)==[pair]
    picks=nodes['testnet']
    assert picks==[bytes([n])*6 for n in (2,3,4)]
    assert main.join(r,pair,48,picks)
    assert r.calls[-1]==(0,picks[0])
    r.calls.clear()
    a=Control(Storage(Memory(s3_button=0)),DryBoard(),time.ticks_diff,True)
    w=web.Web(a,r.ip,lambda:now,dict(mode='sta'))
    d=w.diag=main.Diagnostics(0,r,True)
    d.pair,d.nodes=pair,picks
    w.last_api=0
    with patch.object(gc,'mem_free',lambda:24000,create=True),patch.object(socket,'socket',r.socket):
        for now in range(500,165000,500):
            r.ack=now<80000 or now>=148000
            main.maintenance(w,now,False)
            if now<80000:assert not r.calls
        assert r.calls[::2]==['drop']*3
        assert [b for t,b in r.calls[1::2]]==[picks[1],picks[2],None]
        assert d.failures==d.missed==0 and d.answers==2
        assert not any(k in d.report() for k in ('pair','password','bssid'))
        d.close_check()
        assert r.opened==0
    print('PASS best encrypted node, second and third nodes, SSID fallback, >60 s silent client, gateway recovery')

if __name__=='__main__':
    for action in (None,'pause','stop'):
        base=run('ok',action)
        for kind in ('silent','short','down','never','healthy','wrong','ap','busy'):
            assert run(kind,action)==base
    for n in (108,162):assert run('silent',count=n)==run('ok',count=n)
    assert run('silent',count=108,op='start')==run('ok',count=108,op='start')
    guards()
    mesh()
    print('PASS recovery, gateway and station faults, no-client/AP/OTA/standby guards, pause/resume/stop, exact motor traces')
