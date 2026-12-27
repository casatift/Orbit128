import asyncio
import json
import os
import loader


def dns_reply(q):
    # Accept one uncompressed question, dropping EDNS options. No caching.
    if len(q)<17 or q[2]&248 or q[4:6]!=b'\0\1':
        return
    i=12
    while i<len(q) and q[i]:
        if q[i]>63:
            return
        i+=q[i]+1
    if i>266 or i+5>len(q) or q[i+3:i+5]!=b'\0\1':
        return
    # No AAAA data on this IPv4-only hotspot.
    a=q[i+1:i+3]==b'\0\1'
    rr=b'\xc0\x0c\0\1\0\1\0\0\0\0\0\4\xc0\xa8\4\1' if a else b''
    return q[:2]+b'\x81\x80\0\1'+(b'\0\1' if a else b'\0\0')+b'\0\0\0\0'+q[12:i+5]+rr


async def portal_dns():
    import socket
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.setblocking(False)
        sock.bind(('192.168.4.1',53))
        while True:
            try:
                packet=sock.recvfrom(512)
                if not packet:
                    await asyncio.sleep_ms(30)
                    continue
                q,peer=packet
                if peer[0].startswith('192.168.4.'):
                    answer=dns_reply(q)
                    if answer:
                        sock.sendto(answer,peer)
            except (OSError,MemoryError):
                await asyncio.sleep_ms(30)
            else:
                await asyncio.sleep_ms(3)
    except OSError:
        print('Hotspot DNS unavailable')
    finally:
        sock.close()


async def read_request(reader, host, portal=False):
    buf = b''
    while b'\r\n\r\n' not in buf:
        chunk = await reader.read(384)
        if not chunk or len(buf) + len(chunk) > 3072:
            raise ValueError('headers')
        buf += chunk
    head, body = buf.split(b'\r\n\r\n', 1)
    # Do not copy or decode bulky browser headers that the device never uses.
    start = head.find(b'\r\n')
    if start < 0:
        raise ValueError('headers')
    method, path, ver = head[:start].decode().split()
    fields = {}
    while start >= 0:
        begin = start+2
        start = head.find(b'\r\n',begin)
        end = len(head) if start < 0 else start
        colon = head.find(b':',begin,end)
        if colon <= begin:
            raise ValueError('headers')
        key = head[begin:colon].decode().lower()
        if key in ('host','x-dealer','origin','content-length'):
            if key in fields:
                raise ValueError('headers')
            fields[key] = head[colon+1:end].strip().decode()
    del buf, head, chunk
    authority = fields.get('host','').lower()
    local = authority in (host, host+':80','dealer.local','dealer.local:80')
    if method == 'GET' and local and path.split('?',1)[0] in ('/', '/index.html'):
        return None
    if portal and method in ('GET','HEAD') and (not local or path not in ('/','/index.html','/favicon.ico')):
        return False
    if not local:
        raise ValueError('host')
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


def header(code, mime, size, zipped=False):
    return ('HTTP/1.1 %s\r\nContent-Type: %s; charset=utf-8\r\n%sContent-Length: %d\r\n'
            'Cache-Control: no-store\r\nX-Frame-Options: DENY\r\nConnection: close\r\n\r\n'
            % (code,mime,'Content-Encoding: gzip\r\n' if zipped else '',size)).encode()


def scan_wifi(saved=None, nodes=None):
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
    for raw, bssid, channel, rssi, auth, hidden in rows:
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
        if nodes is not None and auth and len(bssid)==6:
            choices=nodes.setdefault(name,[])
            if not any(entry[1]==bssid for entry in choices):
                choices.append((rssi,bssid))
                choices.sort(reverse=True)
                if len(choices)>3:
                    choices.pop()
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
        self.portal = info['mode']=='ap' and host=='192.168.4.1'
        self.app, self.host, self.clock = app, host, clock
        self.busy = 0
        self.diag = None
        self.last_api = None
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
                msg = await asyncio.wait_for(read_request(reader,self.host,self.portal), 3)
                limit = 35 if type(msg) is tuple else 15 if msg is None or msg is False else 18 if msg.get('op')=='scan' else 3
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
            if msg is False:
                writer.write(b'HTTP/1.1 302 Found\r\nLocation: http://192.168.4.1/\r\n'
                             b'Cache-Control: no-store\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                await writer.drain()
                return
            if msg is None:
                self.app.idle_at = self.clock()
                size = os.stat(loader.folder+'index.html')[6]
                with open(loader.folder+'index.html','rb') as f:
                    part = f.read(1024)
                    writer.write(header('200 OK','text/html',size,part.startswith(b'\x1f\x8b\x08')))
                    while True:
                        if not part:
                            return
                        writer.write(part)
                        await writer.drain()
                        await asyncio.sleep(0)
                        part = f.read(1024)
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
                if op in ('sync','status'):
                    self.last_api = self.clock()
                if op in ('wifi','relock','scan'):
                    a = self.app
                    a.idle_at = self.clock()
                    if a.updating or a.dealer.state!='idle' or a.trial or a.dealer.probe is not None:
                        raise ValueError('busy')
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
                    if op=='sync' and hasattr(os, 'statvfs'):
                        try:
                            fs = os.statvfs(loader.ROOT)
                            result['diag']['free_bytes'] = fs[1]*fs[4]
                        except OSError:
                            pass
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
