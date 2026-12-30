"""Test by-seat dealing on a dry board, including seat changes and round boundaries."""
from test_drive import Storage, Memory, Control, DryBoard, reject
from dealer import BY_SEAT, seat_order
from test_presets import boot, act as preset
from profiles import values
import tempfile

def check(n, cards, extra=0, lead=100, action=None, op='start', **kw):
    seats=[15+round(i*360/n)/2 for i in range(n)]
    config=dict(SEATS=seats,CARDS_EACH=cards,EXTRA_FIRST=extra,DEAL_MODE=BY_SEAT,
                FEED_MS=260,BACK_MS=100,LEAD_PCT=lead,ROUND_BACK=1,SEQ_OFFSET=-5)
    config.update(kw)
    storage=Storage(Memory(s3_button=0))
    storage.save(config)
    app=Control(storage,DryBoard(),lambda a,b:a-b,True)
    d=app.dealer
    def command(cmd,t):
        return app.act(dict(id='byseat',op=cmd,rev=app.revision,serial=app.serial,seat=0,count=7),t)
    command(op,0)
    order=[0]*extra+[i for i in range(n) for _ in range(cards)]
    if op=='shuffle':order=[i%2 for i in range(len(order))]
    if op=='batch':order=[0]*7
    sent=[];intermission=[];acted=False;primes=0
    for t in range(0,800000,5):
        prev=d.phase
        app.tick(t)
        if d.phase=='prefeed' and prev!='prefeed':primes+=1
        if d.phase=='intermission':intermission.append(t)
        if d.phase=='feed' and prev!='feed':
            status=command('status',t)
            assert status['seat']==order[d.count]
            assert d.goal==d.cfg.SEATS[order[d.count]]
            if op=='shuffle':
                assert d.goal==(15,45)[d.count%2]
            if d.count and order[d.count]==order[d.count-1]:
                assert not d.moving
            sent.append((d.count,status['seat'],d.delay,d.reverse_ms))
            if action and not acted and d.count+1==cards+extra:
                command(action,t)
                acted=True
        if d.state=='paused':
            assert action=='pause' and d.count==cards+extra and not app.hw.active
            command('resume',t)
        if d.state=='idle':break
    assert d.state=='idle' and not app.hw.active and d.cfg.DEAL_MODE==BY_SEAT
    if action:assert acted
    if action=='stop':
        assert len(sent)==cards+extra and d.count==0
        return
    assert primes==int(op=='start' and config.get('FIRST_FEED',1))
    assert len(intermission)==(600 if extra and op=='start' else 0)
    assert d.count==len(order) and d.position==15
    assert [x[1] for x in sent]==order+([order[-1]]*2 if config.get('FINAL_FEED') and op=='start' else [])
    assert d.tallies==[order.count(i) for i in range(len(d.tallies))]
    return sent

if __name__=='__main__':
    for n in range(1,7):
        for k in range(1,55):
            plan=seat_order(range(n),k,BY_SEAT)
            assert [plan[i%len(plan)] for i in range(n*k)]==[i//k for i in range(n*k)]
        for lead in (0,100,200):
            check(n,1,lead=lead)
            check(n,3,extra=2,lead=lead,action='pause')
    check(6,54,extra=54)
    check(4,27,action='stop')
    check(4,27,extra=3,op='shuffle')
    check(4,27,op='shuffle')
    check(4,27,extra=3,op='batch')
    data=check(4,27,action='pause')
    assert [i+1 for i,_,_,b in data if b==150]==[27,54,81] and data[-1][-1]==0
    data=check(3,2,extra=1,CURVE=[[1,260,0],[4,240,1]],FINAL_FEED=1)
    assert [b for _,_,_,b in data]==[100,100,200,100,150,100,150,150,0]
    assert [f for _,_,f,_ in data]==[260]*3+[240]*3+[480]*3
    with tempfile.TemporaryDirectory() as folder:
        mem=Memory(s3_button=0)
        app=boot(folder+'/',mem)
        reject(lambda:app.storage.save(dict(DEAL_MODE=5)))
        preset(app,'create',cfg=dict(values(app.saved),DEAL_MODE=BY_SEAT),name='By seat')
        app=boot(folder+'/',mem)
        assert app.saved.DEAL_MODE==BY_SEAT and app.bank.summary()[0][0][5]==BY_SEAT
    print('PASS 324 plans, 1-6 seats, 1-54 each, extras, pauses, stop, timing, batch, shuffle, presets')
