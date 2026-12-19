import asyncio
import network
import time
import settings
import os
import json
import gc
import loader
import board
import machine
from profiles import Storage
from control import Control, DryBoard
from dealer import home_angles, HOME_FRAME_MS
from web import Web, read_wifi, write_wifi, wifi_config, valid_pair, scan_wifi

# OTA keeps settings.py. Migrate the old default without changing custom SSIDs.
AP_NAME = 'Orbit Lite' if settings.AP_NAME == 'Dealer-V2' else settings.AP_NAME
AP_PASSWORD = '88888888'


class Diagnostics:
    def __init__(self, start, radio, station):
        self.last = start
        self.radio = radio
        self.station = station
        self.ms = self.drops = self.errors = 0
        self.down = self.signal = None
        self.next_signal = 0
        self.log = []
        self.pm = None
        self.reset = machine.reset_cause()
        self.reason = 'UNKNOWN'
        for name in ('PWRON','HARD','WDT','DEEPSLEEP','SOFT','BROWN_OUT'):
            if getattr(machine,name+'_RESET',None) == self.reset:
                self.reason = name
                break

    def sample(self, now):
        elapsed = time.ticks_diff(now,self.last)
        if elapsed < 500:
            return
        self.last = now
        self.ms += elapsed
        if not self.station:
            return
        try:
            if not self.radio.isconnected():
                if self.down is None:
                    self.down = self.ms
                    self.drops += 1
                    self.log.append([self.ms,None,self.signal,self.radio_status()])
                    if len(self.log)>6:
                        self.log.pop(0)
                    self.signal = None
                return
            if self.down is not None:
                self.log[-1][1] = self.ms-self.down
                self.down = None
                self.next_signal = self.ms
            if self.ms >= self.next_signal:
                self.next_signal = self.ms+5000
                self.signal = None
                self.signal = self.radio.status('rssi')
        except (OSError, ValueError, RuntimeError, TypeError, AttributeError):
            self.errors += 1

    def radio_status(self):
        try:
            return self.radio.status()
        except (OSError, ValueError, RuntimeError, TypeError, AttributeError):
            return None

    def report(self):
        return dict(ms=self.ms, reset=self.reset, reason=self.reason, pm=self.pm,
                    mem=gc.mem_free(), rssi=self.signal, errors=self.errors,
                    drops=self.drops if self.station else None, log=self.log)


def access_point():
    interface = getattr(network.WLAN, 'IF_AP', None)
    ap = network.WLAN(interface if interface is not None else network.AP_IF)
    ap.active(False)
    ap.active(True)
    try:
        ap.config(ssid=AP_NAME, security=3, key=AP_PASSWORD)
    except (TypeError, AttributeError, ValueError, OSError):
        ap.config(essid=AP_NAME, authmode=3, password=AP_PASSWORD)
    ap.ifconfig(('192.168.4.1','255.255.255.0','192.168.4.1','192.168.4.1'))
    return ap


def join(sta, pair, attempts=48):
    try:
        name,password = pair
        sta.active(True)
        try:
            sta.disconnect()
        except OSError:
            pass
        sta.connect(name,password)
        for _ in range(attempts):
            if sta.isconnected():
                return True
            time.sleep_ms(250)
    except (ValueError, OSError, RuntimeError, TypeError):
        pass
    try:
        sta.disconnect()
    except OSError:
        pass
    sta.active(False)
    return False


def ranked(pairs):
    if len(pairs) < 2:
        return pairs
    by_name = {p[0]:p for p in pairs}
    try:
        visible = [by_name[n] for n,_,_ in scan_wifi(by_name)]
    except (OSError, RuntimeError, ValueError, TypeError, AttributeError, MemoryError):
        visible = []
    # Hidden networks and missed beacons still get a chance.
    return visible + [p for p in pairs if p not in visible]


def connect():
    try:
        network.hostname('dealer')
    except (AttributeError, TypeError, OSError, RuntimeError, ValueError):
        pass
    sta = network.WLAN(network.STA_IF)
    sta.active(False)
    pairs, manual = wifi_config()
    pending = read_wifi('wifi.pending')
    selected = None
    failed = False
    if pending is not None:
        mode = pending.get('mode') if type(pending) is dict else None
        try:
            new, force_ap = pairs, manual
            if valid_pair(pending):
                new = [pending] + [p for p in pairs if p[0]!=pending[0]]
                if len(new)<=10 and join(sta,pending,80):
                    selected, force_ap = pending, False
                else:
                    failed = True
            elif mode=='forget':
                new = [p for p in pairs if p[0]!=pending.get('ssid')]
            elif mode in ('ap','auto') or pending==[]:
                force_ap = mode!='auto'
            elif mode=='saved':
                for p in pairs:
                    if p[0]==pending.get('ssid'):
                        if join(sta,p,80):
                            selected, force_ap = p, False
                        else:
                            failed = True
                        break
            if not failed and (new!=pairs or force_ap!=manual):
                write_wifi(dict(saved=new,ap=force_ap),'wifi.json')
                pairs, manual = new, force_ap
        except OSError:
            failed, selected = True, None
            sta.active(False)
        try:
            os.remove(loader.ROOT+'wifi.pending')
        except OSError:
            pass
    if not manual and not selected and pairs:
        for pair in ranked(pairs):
            if join(sta,pair,48 if len(pairs)==1 else 28):
                selected = pair
                break
    names = [p[0] for p in pairs]
    if selected:
        return sta, dict(mode='sta',ssid=selected[0],failed=failed,saved=names,manual=False)
    hotspot = access_point()
    if sta.active():
        try:
            sta.disconnect()
        except OSError:
            pass
        sta.active(False)
    return hotspot, dict(mode='ap',ssid=AP_NAME,saved=names,
                                manual=manual,failed=failed or (not manual and bool(names)))


def power_on_home(store, park):
    reason = machine.reset_cause()
    marked = False
    try:
        rtc = machine.RTC()
        marker = rtc.memory()
        if marker in (b'orbit-web', b'orbit-s3'):
            rtc.memory(b'')
            marked = True
    except (OSError, AttributeError, ValueError, TypeError):
        pass
    if not settings.ENABLE_HARDWARE:
        return 'off'
    # On this ESP32-C3 a deliberate machine.reset() reports HARD_RESET (2).
    if (marked or loader.trial) and reason == getattr(machine,'HARD_RESET',2):
        if marked and marker == b'orbit-s3' and not loader.trial:
            return 's3'
        return 'restart'
    angle = store.previous_angle(park)
    time.sleep_ms(3000)
    pwm = machine.PWM(machine.Pin(3), freq=50, duty_ns=board.pulse(angle))
    try:
        for angle in home_angles(angle, park):
            time.sleep_ms(HOME_FRAME_MS)
            pwm.duty_ns(board.pulse(angle))
        time.sleep_ms(500)
    finally:
        pwm.deinit()
    store.remember(park)
    return 'sent'


def wait_for_key(pin):
    # This C3 build lacks GPIO wake from deep sleep. Sample S3 between naps.
    while True:
        machine.lightsleep(100)
        if pin.value():
            continue
        start = time.ticks_ms()
        while not pin.value():
            time.sleep_ms(20)
        held = time.ticks_diff(time.ticks_ms(), start)
        time.sleep_ms(50)
        if pin.value() and 2000 <= held < 10000:
            return


def offline(app, radio):
    if app.live and not app.outputs_idle:
        app.hw.standby(True,app.dealer.position)
    app.hw.brake()
    marker = b'orbit-web'
    try:
        radio.active(False)
        if not app.button_enabled:
            machine.deepsleep()
        else:
            wait_for_key(app.hw.button)
            marker = b'orbit-s3'
    finally:
        machine.RTC().memory(marker)
        machine.reset()


async def run():
    start = time.ticks_ms()
    store = Storage()
    hw = DryBoard()
    app = Control(store, hw, time.ticks_diff)
    global home_status
    home_status = power_on_home(store, app.saved.PARK)
    app.allow_arm = settings.ENABLE_HARDWARE
    if home_status == 's3' and app.allow_arm and app.button_enabled and hw.button.value():
        app.arm(time.ticks_ms())
    print('S1 boot', machine.reset_cause(), home_status, app.saved.PARK)
    ap, info = connect()
    info['home'] = home_status
    info['boot_park'] = app.saved.PARK
    address = ap.ifconfig()[0]
    try:
        web = Web(app, address, time.ticks_ms, info)
        web.diag = Diagnostics(start,ap,info['mode']=='sta')
        if info['mode']=='sta':
            def power_save(enabled):
                try:
                    ap.config(pm=network.WLAN.PM_POWERSAVE if enabled else network.WLAN.PM_NONE)
                    web.diag.pm = ap.config('pm')
                except (OSError,ValueError,AttributeError,TypeError,RuntimeError):
                    web.diag.pm = None
            app.wifi_pm = power_save
            power_save(False)
        gc.collect()
        server = await asyncio.start_server(web.serve, address, 80, backlog=3)
        with open(loader.folder+'index.html','rb') as f:
            if not f.read(15).startswith(b'<!doctype html>'):
                raise ValueError('html')
        loader.ready()
        print(AP_NAME, address, 'locked', ap.active(), gc.mem_free())
        while True:
            now = time.ticks_ms()
            app.tick(now)
            app.checkpoint()
            if (time.ticks_diff(now,web.diag.last)>=500 and not web.busy
                    and app.dealer.state=='idle' and not app.dealer.moving
                    and not app.trial and not app.updating and gc.mem_free()<20000):
                gc.collect()
            web.diag.sample(now)
            if app.idle_power(now,web.busy):
                offline(app,ap)
            await asyncio.sleep_ms(15 if app.quiet else 3)
    finally:
        app.hw.brake()


def start():
    asyncio.run(run())
