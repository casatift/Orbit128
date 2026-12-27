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
from profiles import Storage, Bank
from control import Control, DryBoard
from web import Web, read_wifi, write_wifi, wifi_config, valid_pair, scan_wifi, portal_dns

# OTA keeps settings.py. Migrate the old default without changing custom SSIDs.
AP_NAME = 'Orbit Lite' if settings.AP_NAME == 'Dealer-V2' else settings.AP_NAME
AP_PASSWORD = '88888888'


class Diagnostics:
    def __init__(self, start, radio, station):
        self.last = start
        self.radio = radio
        self.station = station
        self.ms = self.drops = self.errors = 0
        self.retries = self.missed = self.answers = 0
        self.next_try = self.next_check = self.sent = self.next_ip = 0
        self.sock = self.gateway = None
        self.pending = False
        self.rejoin_at = 0
        self.pair = self.channel = None
        self.nodes = ()
        self.node = self.failures = 0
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
                try:
                    self.channel = self.radio.config('channel')
                except (OSError,ValueError,TypeError,AttributeError,RuntimeError):
                    self.channel = None
        except (OSError, ValueError, RuntimeError, TypeError, AttributeError):
            self.errors += 1

    def radio_status(self):
        try:
            return self.radio.status()
        except (OSError, ValueError, RuntimeError, TypeError, AttributeError):
            return None

    def close_check(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def gateway_check(self, gateway):
        # A non-recursive DNS question for the root NS. Any matching DNS reply
        # (including REFUSED) proves a round trip. Never query a public resolver.
        import socket
        if self.sock is not None:
            try:
                packet = self.sock.recvfrom(512)
            except OSError as e:
                if e.args and e.args[0] not in (11,35,110):
                    self.close_check()
                    self.missed = 0
                    return
                packet = None
            if packet:
                data, peer = packet
                if (peer[0]==gateway and peer[1]==53 and len(data)>=12
                        and data[:2]==self.tag and data[2]&128):
                    self.answers = min(2,self.answers+1)
                    self.failures = 0
                    self.missed = 0
                    self.close_check()
            if self.sock is not None and self.ms-self.sent>=2000:
                self.close_check()
                if self.answers>=2:
                    self.missed = min(3,self.missed+1)
        if self.sock is None and self.ms>=self.next_check:
            self.sent = self.ms
            self.next_check = self.ms+4000
            self.tag = os.urandom(2)
            self.sock = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
            self.sock.setblocking(False)
            self.sock.sendto(self.tag+b'\0\0\0\1\0\0\0\0\0\0\0\0\2\0\1',(gateway,53))

    def watch(self, web, now):
        if not self.station:
            return
        a = web.app
        self.pending = False
        try:
            if (a.quiet and not self.rejoin_at) or a.trial or a.dealer.probe is not None or a.updating:
                self.close_check()
                self.missed = 0
                return
            if self.rejoin_at:
                self.pending = self.ms>=self.rejoin_at
                return
            if self.down is not None:
                self.next_ip = 0
                self.close_check()
                self.missed = 0
                # Give the ESP32's own reconnect loop the first attempt.
                self.pending = self.ms-self.down>=10000 and self.ms>=self.next_try
                return
            if self.ms>=self.next_ip:
                ip, mask, gateway, dns = self.radio.ifconfig()
                self.next_ip = self.ms+10000
                if ip and ip!='0.0.0.0':
                    web.host = ip
                if self.gateway!=gateway:
                    self.close_check()
                    self.gateway = gateway
                    self.answers = self.missed = 0
            gateway = self.gateway
            # An absent client is not itself a failure. Keep checking the router
            # after a minute of silence, even if an earlier retry failed.
            age = time.ticks_diff(now,web.last_api) if web.last_api is not None else self.ms
            if age<0:
                age = 60000
            if (not gateway or
                    not (gateway.startswith('192.168.') or gateway.startswith('10.') or
                         (gateway.startswith('172.') and 16<=int(gateway.split('.')[1])<=31))):
                self.close_check()
                self.missed = 0
                return
            if age<2000:
                self.missed = self.failures = 0
            if self.answers<2 or age>=4000 or self.sock is not None:
                self.gateway_check(gateway)
            self.pending = self.missed>=3 and age>=12000 and self.ms>=self.next_try
        except (OSError,AttributeError,ValueError,RuntimeError,TypeError,MemoryError):
            self.close_check()
            self.missed = 0
            self.errors += 1

    def retry(self, web, now):
        self.pending = False
        try:
            if not self.rejoin_at:
                if self.ms<self.next_try:
                    return
                if self.radio.isconnected():
                    if self.down is not None or self.missed<3:
                        return
                    if web.last_api is not None and 0<=time.ticks_diff(now,web.last_api)<12000:
                        return
                self.retries += 1
                self.failures = min(4,self.failures+1)
                self.close_check()
                self.missed = 0
                self.next_try = self.ms+15000*self.failures
                # ESP-IDF can reject a new BSSID immediately after disconnect.
                # Cancel its automatic retry first and yield to the motor loop.
                self.rejoin_at = self.ms+500
                self.radio.disconnect()
                return
            if self.ms<self.rejoin_at:
                return
            self.rejoin_at = 0
            self.next_ip = self.next_signal = 0
            if self.radio.isconnected():
                return
            if not self.pair:
                self.radio.connect()
                return
            # After repeated failures, allow normal SSID discovery in case
            # the device moved since the boot scan. Never change SSIDs.
            if len(self.nodes)>1 and self.failures<len(self.nodes):
                self.node = (self.node+1)%len(self.nodes)
                try:
                    self.radio.connect(self.pair[0],self.pair[1],bssid=self.nodes[self.node])
                    return
                except (OSError,TypeError,RuntimeError,ValueError):
                    self.errors += 1
            self.node = -1
            self.radio.connect(self.pair[0],self.pair[1])
        except (OSError,AttributeError,ValueError,RuntimeError,TypeError,MemoryError):
            self.errors += 1

    def report(self):
        return dict(ms=self.ms, reset=self.reset, reason=self.reason, pm=self.pm,
                    mem=gc.mem_free(), rssi=self.signal, errors=self.errors,
                    retries=self.retries, missed=self.missed, channel=self.channel,
                    replies=self.answers, nodes=len(self.nodes),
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


def join(sta, pair, attempts=48, choices=None):
    try:
        name,password = pair
        sta.active(True)
        try:
            sta.disconnect()
        except OSError:
            pass
        if choices:
            try:
                sta.connect(name,password,bssid=choices[0])
                for _ in range(28):
                    if sta.isconnected():
                        return True
                    time.sleep_ms(250)
            except (OSError,TypeError,RuntimeError,ValueError):
                pass
            choices.clear()
            sta.disconnect()
            time.sleep_ms(500)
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


def ranked(pairs,nodes):
    if not pairs:
        return pairs
    by_name = {p[0]:p for p in pairs}
    try:
        visible = [by_name[n] for n,_,_ in scan_wifi(by_name,nodes)]
        for name in nodes:
            rows = nodes[name]
            nodes[name] = [b for r,b in rows if r>=rows[0][0]-15]
    except (OSError, RuntimeError, ValueError, TypeError, AttributeError, MemoryError):
        nodes.clear()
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
    nodes = {}
    failed = False
    if pending is not None:
        mode = pending.get('mode') if type(pending) is dict else None
        try:
            new, force_ap = pairs, manual
            if valid_pair(pending):
                new = [pending] + [p for p in pairs if p[0]!=pending[0]]
                ranked([pending],nodes)
                if len(new)<=10 and join(sta,pending,80,nodes.get(pending[0])):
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
                        ranked([p],nodes)
                        if join(sta,p,80,nodes.get(p[0])):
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
        nodes.clear()
        for pair in ranked(pairs,nodes):
            if join(sta,pair,48 if len(pairs)==1 else 28,nodes.get(pair[0])):
                selected = pair
                break
    names = [p[0] for p in pairs]
    if selected:
        return sta, dict(mode='sta',ssid=selected[0],failed=failed,saved=names,manual=False), selected, nodes.get(selected[0],())
    hotspot = access_point()
    if sta.active():
        try:
            sta.disconnect()
        except OSError:
            pass
        sta.active(False)
    return hotspot, dict(mode='ap',ssid=AP_NAME,saved=names,
                                manual=manual,failed=failed or (not manual and bool(names))), None, ()


def s3_wake():
    # Only a deliberate S3 wake can unlock on restart. Cold boot never drives S1.
    try:
        rtc = machine.RTC()
        marker = rtc.memory()
        if marker in (b'orbit-web', b'orbit-s3'):
            rtc.memory(b'')
        return (marker == b'orbit-s3' and not loader.trial and
                machine.reset_cause() == getattr(machine,'HARD_RESET',2))
    except (OSError, AttributeError, ValueError, TypeError):
        return False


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


def maintenance(web, now, gap):
    a, diag = web.app, web.diag
    due = time.ticks_diff(now,diag.last)>=500
    if due:
        diag.sample(now)
        diag.watch(web,now)
    if not (due or gap or diag.pending):
        return
    d = a.dealer
    if web.busy or a.trial or a.updating or d.probe is not None:
        return
    # In multi-seat deals S1 may move throughout every gap. In that case
    # issue the nonblocking Wi-Fi command just after an S1 update, M2 off.
    if d.moving:
        if (diag.pending and not a.quiet and d.phase=='turn' and d.count
                and (d.hold or d.written==now) and time.ticks_diff(now,d.last_card)<20):
            diag.retry(web,now)
        return
    if d.state not in ('idle','paused') and not gap:
        return
    if (due or gap) and gc.mem_free() < (16000 if gap else 20000):
        gc.collect()
    if diag.pending and (not a.quiet or diag.rejoin_at):
        diag.retry(web,now)


async def run():
    start = time.ticks_ms()
    store = Storage()
    hw = DryBoard()
    app = Control(store, hw, time.ticks_diff)
    app.allow_arm = settings.ENABLE_HARDWARE
    if s3_wake() and app.allow_arm and app.button_enabled and hw.button.value():
        app.arm(time.ticks_ms())
    ap, info, pair, nodes = connect()
    info['home'] = 's3' if app.live else 'off'
    address = ap.ifconfig()[0]
    try:
        gc.collect()
        app.bank = Bank(store, loader.ROOT)
        app.bank.load(app.saved)
        web = Web(app, address, time.ticks_ms, info)
        web.diag = Diagnostics(start,ap,info['mode']=='sta')
        if info['mode']=='sta':
            web.diag.pair, web.diag.nodes = pair, nodes
            def power_save(enabled):
                try:
                    ap.config(pm=network.WLAN.PM_POWERSAVE if enabled else network.WLAN.PM_NONE)
                    web.diag.pm = ap.config('pm')
                except (OSError,ValueError,AttributeError,TypeError,RuntimeError):
                    web.diag.pm = None
            app.wifi_pm = power_save
            power_save(False)
        gc.collect()
        # DHCP may return a new address. The HTTP Host check follows web.host.
        listen = '0.0.0.0' if web.diag.station else address
        server = await asyncio.start_server(web.serve, listen, 80, backlog=3)
        with open(loader.folder+'index.html','rb') as f:
            magic = f.read(15)
            if magic != b'<!doctype html>' and magic[:3] != b'\x1f\x8b\x08':
                raise ValueError('html')
        if web.portal:
            asyncio.create_task(portal_dns())
        loader.ready()
        print(AP_NAME, address, 'locked', ap.active(), gc.mem_free())
        while True:
            now = time.ticks_ms()
            count = app.dealer.count
            app.tick(now)
            app.checkpoint()
            # The first tick of an inter-card gap has the whole 50 ms available.
            gap = app.dealer.count>count and app.dealer.phase=='turn'
            maintenance(web, now, gap)
            if app.idle_power(now,web.busy):
                offline(app,ap)
            await asyncio.sleep_ms(15 if app.quiet else 3)
    finally:
        app.hw.brake()


def start():
    asyncio.run(run())
