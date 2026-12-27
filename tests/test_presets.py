"""Run only in a temporary directory with a simulated board."""
import json, tempfile, os
from test_drive import DryBoard, Storage, Memory, Control, values, root
from profiles import Bank

def boot(path, mem):
    db=Storage(mem)
    app=Control(db,DryBoard(),lambda a,b:a-b)
    app.bank=Bank(db,path)
    app.bank.load(app.saved)
    return app

def act(app,action,**k):
    return app.act(dict(op='preset',id='test',serial=app.serial,rev=app.revision,action=action,**k),0)

def check():
    with tempfile.TemporaryDirectory() as folder:
        path=folder+'/'
        mem=Memory(s3_button=0)
        app=boot(path,mem)
        original=values(app.saved)
        cfg=dict(original,CURVE=[[1,320,0]]+[[i,290,1] for i in range(2,33)],FEED_MS=320,ROUND_BACK=1,VOLT_PCT=10,FINAL_FEED=1)
        def reject(action,**kw):
            try:act(app,action,**kw)
            except ValueError:return
            raise AssertionError(action)
        r=act(app,'create',cfg=cfg,name='纸牌')
        assert r['bank'][1:]==[0,False]
        assert r['cfg']['CURVE'][-1]==(32,290,1)
        reject('create',name='纸牌',cfg=original)
        reject('create',name='   ',cfg=original)
        reject('create',name='offset',cfg=dict(original,SEATS=[6,20,40]))
        reject('create',name='bad',cfg=dict(original,TURN_DPS=0))
        app.act(dict(op='save',cfg=dict(BACK_MS=211),id='ui',serial=app.serial,rev=app.revision),1)
        app=boot(path,mem)
        assert app.saved.BACK_MS==211 and app.bank.modified
        assert act(app,'use',slot=0)['cfg']['BACK_MS']==original['BACK_MS']
        act(app,'create',name='同人数',cfg=original)
        act(app,'update',slot=1,cfg=dict(original,VOLT_PCT=2))
        act(app,'rename',slot=1,name='新牌')
        reject('update',slot=0,cfg=cfg)
        for i in range(6):act(app,'copy',slot=0,name='预设'+str(i))
        reject('copy',slot=1,name='overflow')
        app=boot(path,mem)
        assert len(app.bank.items)==8 and app.bank.items[1][1]=='新牌' and app.saved.VOLT_PCT==2
        for state in ('running','paused'):
            app.dealer.state=state
            for action in ('use','delete','update','create','rename','copy'):
                reject(action,slot=0,cfg=cfg,name='X')
        app.dealer.state='idle'
        act(app,'delete',slot=1)
        assert app.bank.selected==-1 and app.saved.VOLT_PCT==2
        c=dict(original,SEATS=[15,45,75,105,135,165],CARDS_EACH=18,DEAL_MODE=2,HOLD_MS=188)
        act(app,'create',name='六人',cfg=c)
        for i in range(3):
            x=act(app,'use',slot=0)
            assert x['cfg']['TURN_DPS']==90 and x['total']==108
            x=act(app,'use',slot=1)
            assert app.saved.turn_dps==72 and app.saved.return_dps==135 and app.saved.HOLD_MS==188
        assert not hasattr(app.hw,'s1') and not app.hw.active
        with open(app.bank.path(0),'wb') as f:f.write(b'broken')
        app=boot(path,mem)
        assert app.bank.items[0]==[0,None] and app.bank.selected==1
        reject('use',slot=0)
        assert app.saved.CARDS_EACH==18
        act(app,'delete',slot=0)
        print('PASS 8 slots, 32 points, reboot, save isolation, update, duplicate names, delete, busy, 6-player scaling, corrupt file, no motion')

if __name__=='__main__':check()

