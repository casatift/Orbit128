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
from web import Web, read_wifi, write_wifi, wifi_config, valid_pair, scan_wifi

# OTA keeps the original device settings.py, including its old AP key.
AP_PASSWORD = '88888888'


def access_point():
    interface = getattr(network.WLAN, 'IF_AP', None)
    ap = network.WLAN(interface if interface is not None else network.AP_IF)
    ap.active(False)
    ap.active(True)
    try:
        ap.config(ssid=settings.AP_NAME, security=3, key=AP_PASSWORD)
    except (TypeError, AttributeError, ValueError, OSError):
        ap.config(essid=settings.AP_NAME, authmode=3, password=AP_PASSWORD)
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
    return hotspot, dict(mode='ap',ssid=settings.AP_NAME,saved=names,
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
        # At 50 Hz a 0.9 degree step corresponds to 45 servo degrees/s.
        while angle != park:
            time.sleep_ms(20)
            angle = min(park, angle+.9) if angle < park else max(park, angle-.9)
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
    if app.live and not app.quiet:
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
        if info['mode']=='sta':
            try:
                normal = ap.config('pm')
                def power_save(enabled):
                    try:
                        ap.config(pm=network.WLAN.PM_POWERSAVE if enabled else normal)
                    except (OSError,ValueError,AttributeError,TypeError):
                        pass
                app.wifi_pm = power_save
            except (OSError,ValueError,AttributeError,TypeError):
                pass
        web = Web(app, address, time.ticks_ms, info)
        gc.collect()
        server = await asyncio.start_server(web.serve, address, 80, backlog=3)
        with open(loader.folder+'index.html','rb') as f:
            if not f.read(15).startswith(b'<!doctype html>'):
                raise ValueError('html')
        loader.ready()
        print(settings.AP_NAME, address, 'locked', ap.active(), gc.mem_free())
        while True:
            now = time.ticks_ms()
            app.tick(now)
            app.checkpoint()
            if app.idle_power(now,web.busy):
                offline(app,ap)
            await asyncio.sleep_ms(15 if app.quiet else 3)
    finally:
        app.hw.brake()


def start():
    asyncio.run(run())
