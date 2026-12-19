import asyncio
import json
import os
import loader


async def read_request(reader, host):
    buf = b''
    while b'\r\n\r\n' not in buf:
        chunk = await reader.read(384)
        if not chunk or len(buf) + len(chunk) > 3072:
            raise ValueError('headers')
        buf += chunk
    head, body = buf.split(b'\r\n\r\n', 1)
    lines = head.decode().split('\r\n')
    method, path, ver = lines[0].split()
    fields = {}
    for line in lines[1:]:
        k, v = line.split(':',1)
        fields[k.lower()] = v.strip()
    authority = fields.get('host','').lower()
    if authority not in (host, host+':80','dealer.local','dealer.local:80'):
        raise ValueError('host')
    if method == 'GET' and path in ('/', '/index.html'):
        return None
    if method != 'POST' or path not in ('/api','/update') or fields.get('x-dealer') != '1':
        raise ValueError('request')
    origin = fields.get('origin')
    if origin and origin.lower() != 'http://'+authority.split(':')[0]:
        raise ValueError('origin')
    length = int(fields.get('content-length','0'))
    if path=='/update':
        return (body,length)
    if not 0 < length <= 1536:
        raise ValueError('size')
    if len(body) < length:
        body += await reader.readexactly(length-len(body))
    data = json.loads(body[:length].decode())
    if type(data) is not dict:
        raise ValueError('format')
    return data


def header(code, mime, size):
    return ('HTTP/1.1 %s\r\nContent-Type: %s; charset=utf-8\r\nContent-Length: %d\r\n'
            'Cache-Control: no-store\r\nX-Frame-Options: DENY\r\nConnection: close\r\n\r\n'
            % (code,mime,size)).encode()


def scan_wifi(saved=None):
    import network
    import gc
    gc.collect()
    sta = network.WLAN(network.STA_IF)
    active = sta.active()
    try:
        if not active:
            sta.active(True)
        rows = sta.scan()
    finally:
        if not active:
            sta.active(False)
    found = {}
    for raw, _, channel, rssi, auth, hidden in rows:
        if not raw or hidden or not 1 <= channel <= 14 or len(raw) > 32:
            continue
        try:
            name = raw.decode()
        except (UnicodeError, ValueError):
            continue
        if any(ord(ch)<32 for ch in name):
            continue
        if saved is not None and (name not in saved or auth == 0):
            continue
        if name not in found or rssi > found[name][1]:
            found[name] = (name, rssi, auth != 0)
    return sorted(found.values(), key=lambda row: -row[1])[:32]


def write_wifi(data, file):
    raw = json.dumps(data).encode()
    tmp = loader.ROOT+'wifi.tmp'
    with open(tmp,'wb') as f:
        if f.write(raw) != len(raw):
            raise OSError('write')
    os.rename(tmp,loader.ROOT+file)


def read_wifi(file):
    try:
        with open(loader.ROOT+file) as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return None


def valid_pair(row):
    return (type(row) is list and len(row)==2 and type(row[0]) is str
            and type(row[1]) is str and 1 <= len(row[0].encode()) <= 32
            and 8 <= len(row[1].encode()) <= 63
            and '\x00' not in row[0] and '\x00' not in row[1])


def wifi_config():
    data = read_wifi('wifi.json')
    if valid_pair(data):
        return [data], False
    if type(data) is dict and type(data.get('saved')) is list:
        return [p for p in data['saved'] if valid_pair(p)][:10], data.get('ap') is True
    return [], False


def stage_wifi(msg):
    mode, name = msg.get('mode'), msg.get('ssid')
    pairs,_ = wifi_config()
    names = [p[0] for p in pairs]
    if mode=='sta':
        data = [name,msg.get('password')]
        if not valid_pair(data):
            raise ValueError('wifi')
        if name not in names and len(pairs)>=10:
            raise ValueError('full')
    elif mode in ('forget','saved') and name in names:
        data = dict(mode=mode,ssid=name)
    elif mode in ('auto','ap'):
        data = dict(mode=mode)
    else:
        raise ValueError('wifi')
    write_wifi(data,'wifi.pending')


class Web:
    def __init__(self, app, host, clock, info):
        self.info = info
        self.app, self.host, self.clock = app, host, clock
        self.busy = 0
        self.diag = None
        self.rejected = 0
        self.timeouts = 0
        self.lowmem = 0
        with open(loader.folder+'build.txt') as f:
            self.build=int(f.read())

    async def serve(self, reader, writer):
        try:
            self.busy += 1
            if self.busy <= 3:
                # Only OTA needs the long deadline. Idle sockets release their slot early.
                msg = await asyncio.wait_for(read_request(reader,self.host), 3)
                limit = 35 if type(msg) is tuple else 15 if msg is None else 18 if msg.get('op')=='scan' else 3
                await asyncio.wait_for(self.respond(msg,reader,writer), limit)
            else:
                self.rejected += 1
        except asyncio.TimeoutError:
            self.timeouts += 1
        except MemoryError:
            self.lowmem += 1
        except (OSError, EOFError, ValueError):
            pass
        finally:
            self.busy -= 1
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def respond(self, msg, reader, writer):
        try:
            if msg is None:
                self.app.idle_at = self.clock()
                size = os.stat(loader.folder+'index.html')[6]
                writer.write(header('200 OK','text/html',size))
                with open(loader.folder+'index.html','rb') as f:
                    while True:
                        part = f.read(1024)
                        if not part:
                            return
                        writer.write(part)
                        await writer.drain()
                        await asyncio.sleep(0)
            update = type(msg) is tuple
            if update:
                if self.app.updating or self.app.live or self.app.dealer.state!='idle':
                    raise ValueError('locked_only')
                self.app.updating=True
                accepted=False
                try:
                    import ota
                    build=await ota.receive(reader,msg[0],msg[1],self.build)
                    asyncio.create_task(reboot())
                    accepted=True
                    result={'build':build}
                finally:
                    self.app.updating=accepted
            else:
                if msg.get('op') not in ('status','sync','stop','abort') and msg.get('rig')!='six':
                    raise ValueError('reload')
                op = msg.get('op')
                if op in ('wifi','relock','scan'):
                    a = self.app
                    a.idle_at = self.clock()
                    relock = op=='wifi' and msg.get('mode') in ('forget','saved') and msg.get('relock') is True
                    if a.updating or a.dealer.state!='idle' or a.trial or a.dealer.probe is not None or (op!='relock' and a.live and not relock):
                        raise ValueError('locked_only')
                    if msg.get('serial')!=a.serial or msg.get('rev')!=a.revision:
                        raise ValueError('stale')
                    if op=='scan':
                        try:
                            result={'networks':scan_wifi()}
                        except (OSError, RuntimeError, ValueError, MemoryError):
                            raise ValueError('scan')
                    else:
                        if op=='wifi':
                            stage_wifi(msg)
                        a.hw.brake()
                        a.updating=True
                        asyncio.create_task(reboot())
                        result={'reboot':True}
                else:
                    result = self.app.act(msg,self.clock())
                if op=='sync':
                    result['network']=self.info
                    result['ip']=self.host
                if op in ('sync','status') and msg.get('diag') is True and self.diag:
                    result['diag']=self.diag.report()
                    result['diag']['busy']=self.rejected
                    result['diag']['timeouts']=self.timeouts
                    result['diag']['lowmem']=self.lowmem
                result['build']=self.build
            code = '200 OK'
        except (ValueError,TypeError,KeyError,IndexError,OverflowError) as exc:
            result = {'error':str(exc)[:70] if type(exc) is ValueError else 'request'}
            code = '400 Bad Request'
        except OSError:
            result = {'error':'io'}
            code = '500 Internal Server Error'
        data = json.dumps(result).encode()
        writer.write(header(code,'application/json',len(data))+data)
        await writer.drain()


async def reboot():
    import machine
    await asyncio.sleep_ms(1300)
    try:
        rtc = machine.RTC()
        if not rtc.memory():
            rtc.memory(b'orbit-web')
    except (OSError, AttributeError, ValueError, TypeError):
        pass
    machine.reset()
