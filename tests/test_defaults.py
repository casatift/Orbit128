"""First boot, optional button, persistence and full-round tests without hardware."""
import json
import sys
import types
from pathlib import Path
from test_drive import Memory, Control, DryBoard, Storage, reject
from profiles import checksum


class Pin:
    IN, PULL_UP = 1, 2

    def __init__(self, number, mode, pull):
        assert number == 1 and mode == self.IN and pull is None

    def init(self, mode, pull):
        assert mode == self.IN and pull == self.PULL_UP


class ADC:
    ATTN_11DB = 3
    uv = 1306000

    def __init__(self, pin): pass
    def atten(self, mode): assert mode == self.ATTN_11DB
    def read_uv(self): return self.uv


class SimBoard(DryBoard):
    def __init__(self, start, button, deg):
        self.button = button
        self.turn(start)
        self.brake()


def boot(nvs):
    app = Control(Storage(nvs), DryBoard(), lambda a,b: a-b)
    app.allow_arm = True
    for t in range(100):
        app.tick(t)
    assert not app.live and not hasattr(app.hw, 's1')
    return app


def cmd(app, op, **args):
    return app.act(dict(id='test', op=op, rev=app.revision, serial=app.serial, **args), 100)


def verify(reference=None):
    sys.modules['machine'] = types.SimpleNamespace(Pin=Pin, ADC=ADC, PWM=None, Timer=None)
    sys.modules['motors'] = types.SimpleNamespace(PERIOD=20,
        MotorsController=types.SimpleNamespace(motors_period_cb=True))
    import board
    board.Board = SimBoard
    nvs = Memory()
    app = boot(nvs)
    status = json.loads(json.dumps(cmd(app, 'sync')))
    assert status['locked'] and status['can_arm'] and status['button_enabled']
    assert status['power'] == [0,0] and status['servo'] == 180
    assert status['presets'] == {'4':[[15,60,105,150],27,0],'6':[[15,45,75,105,135,165],1,0]}
    if reference:
        snapshot = json.loads(Path(reference).read_text(encoding='utf8'))
        snapshot['cfg'].setdefault('ROUND_BACK',0)
        snapshot['cfg'].setdefault('FINAL_FEED',0)
        snapshot['cfg'].setdefault('FIRST_FEED',1)
        snapshot['cfg'].setdefault('VOLT_PCT',0)
        for k in tuple(snapshot['cfg']):
            if k.startswith('EDGE_'):
                del snapshot['cfg'][k]
        for key in ('cfg','presets','servo','button_enabled','power'):
            assert status[key] == snapshot[key], key
        print('PASS device snapshot',len(status['cfg']),'fields plus presets and device options')
    cmd(app, 'arm')
    cmd(app, 'start')
    for now in range(101, 200000):
        app.tick(now)
        if app.dealer.state == 'idle':
            break
    d = app.dealer
    assert d.state == 'idle' and d.count == 108 and d.position == 15
    assert d.tallies == [27]*4 and app.presses == 0 and not app.hw.active
    print('PASS open input, web unlock, 108 cards, park, simulated duration', now-100, 'ms')

    ADC.uv = 76000
    app = boot(nvs)
    assert not app.can_arm()
    reject(lambda: cmd(app, 'arm'))
    cmd(app, 'button', enabled=False)
    assert app.can_arm() and not boot(nvs).button_enabled
    ADC.uv = 1306000
    store = Storage(nvs)
    store.save_servo(270)
    store.save(dict(FEED_MS=390, HOLD_MS=123, LEAD_PCT=30))
    store.save_power(1,3)
    app = boot(nvs)
    assert not app.button_enabled and app.power == (1,3) and app.servo == 270
    assert (app.saved.FEED_MS, app.saved.HOLD_MS, app.saved.LEAD_PCT) == (390,123,30)
    version, seq, data = json.loads(nvs['config_a'][8:])
    del data['LEAD_PCT'], data['presets']['4'][3:]
    raw = json.dumps([version,seq,data]).encode()
    nvs['config_a'] = checksum(raw)+raw
    old = Storage(nvs).load()
    assert (old.HOLD_MS,old.LEAD_PCT,old.BRAKE_MS) == (150,50,60)
    for mem, expected in [(Memory(),True), (Memory(power_v2=30),False),
                          (Memory(power_min=10),False), (Memory(s3_button=0),False)]:
        assert boot(mem).button_enabled == expected
        for power in [(3,10),(0,0)]:
            Storage(mem).save_power(*power)
            assert boot(mem).button_enabled == expected
    print('PASS held input, S3 opt-out, saved profiles, older defaults and sleep modes')


if __name__ == '__main__':
    verify(*sys.argv[1:])
