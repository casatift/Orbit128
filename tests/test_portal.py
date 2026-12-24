"""No hardware or network required. Exercise hotspot DNS, HTTP and Wi-Fi changes."""
import asyncio, json, socket, struct, sys, tempfile, types
from pathlib import Path
from unittest.mock import patch
from test_drive import Memory, Control, Storage, DryBoard, root

sys.modules['machine']=types.SimpleNamespace()
import loader, web
loader.folder=str(root)+'/'
ip='192.168.4.1'


def query(host,kind=1):
    name=b''.join(bytes([len(label)])+label.encode() for label in host.split('.'))+b'\0'
    return struct.pack('!6H',100,256,1,0,0,0)+name+struct.pack('!HH',kind,1)


class Writer:
    def __init__(self): self.data=b''
    def write(self,data): self.data+=data
    async def drain(self): pass
    def close(self): pass
    async def wait_closed(self): pass


async def request(w,host,path='/',msg=None,origin=None):
    body=b'' if msg is None else json.dumps(msg).encode()
    method='GET' if msg is None else 'POST'
    head=f'{method} {path} HTTP/1.1\r\nHost: {host}\r\n'
    if body:
        head+=f'X-Dealer: 1\r\nContent-Length: {len(body)}\r\nOrigin: http://{origin or host}\r\n'
    r=asyncio.StreamReader()
    r.feed_data((head+'\r\n').encode()+body)
    r.feed_eof()
    sink=Writer()
    await w.serve(r,sink)
    return sink.data


async def check_dns_task():
    sent=[]
    packet=query('captive.apple.com')
    incoming=[(packet,('192.168.4.2',54111)),(packet,('192.168.5.5',54111)),None]
    class Datagram:
        def setblocking(self,flag): assert not flag
        def bind(self,addr): assert addr==(ip,53)
        def recvfrom(self,size):
            assert size==512
            if not incoming: raise BlockingIOError()
            return incoming.pop()
        def sendto(self,buf,addr): sent.append((buf,addr))
        def close(self): self.closed=True
    sock=Datagram()
    async def sleep(ms):
        if sent and ms==30:raise asyncio.CancelledError()
    with patch.object(socket,'socket',return_value=sock),patch.object(asyncio,'sleep_ms',sleep,create=True):
        try:await web.portal_dns()
        except asyncio.CancelledError:pass
    assert sock.closed and sent==[(web.dns_reply(packet),('192.168.4.2',54111))]


async def run():
    await check_dns_task()
    app=Control(Storage(Memory(s3_button=0)),DryBoard(),lambda a,b:a-b,True)
    ap=web.Web(app,ip,lambda:100,{'mode':'ap'})
    sta=web.Web(app,ip,lambda:100,{'mode':'sta'})
    assert ap.portal and not sta.portal
    for host,path in [('captive.apple.com','/hotspot-detect.html'),
                      ('connectivitycheck.gstatic.com','/generate_204'),
                      ('connectivitycheck.platform.hicloud.com','/generate_204'),
                      ('www.msftconnecttest.com','/connecttest.txt'),
                      ('connect.rom.miui.com','/generate_204')]:
        packet=query(host)
        reply=web.dns_reply(packet)
        assert struct.unpack('!6H',reply[:12])==(100,33152,1,1,0,0)
        assert reply[12:-16]==packet[12:]
        assert struct.unpack('!HHHIH4s',reply[-16:])==(49164,1,1,0,4,socket.inet_aton(ip))
        assert web.dns_reply(query(host,28))[6:8]==b'\0\0'
        result=await request(ap,host,path)
        assert result.startswith(b'HTTP/1.1 302') and b'Location: http://192.168.4.1/\r\n' in result
        assert not await request(sta,host,path)
        assert not await request(ap,host,'/api',{'op':'sync'})
        assert not await request(ap,ip,'/api',{'op':'sync'},origin=host)
    assert not any(web.dns_reply(packet[:i]) for i in range(len(packet)))
    assert web.dns_reply(packet[:12]+b'\xc0\x0c'+packet[-4:]) is None
    for w in (ap,sta):
        assert (await request(w,ip,'/?source=wifi')).endswith((root/'index.html').read_bytes())
        assert (await request(w,'dealer.local','/index.html')).startswith(b'HTTP/1.1 200')
    print('PASS hotspot DNS, phone and PC redirects, control page, station isolation')
    async def restart():pass
    web.reboot=restart
    web.scan_wifi=lambda:[('Local',-40,True)]
    def data(op,**kw):
        return dict(op=op,id='test',rig='six',serial=0,rev=0,**kw)
    async def api(msg):
        result=await request(ap,ip,'/api',msg)
        return json.loads(result.split(b'\r\n\r\n',1)[1])
    for live in (True,False):
        app.live=live
        assert (await api(data('scan')))['networks'][0][0]=='Local'
        assert not app.updating and app.live==live
        for state in ('running','paused'):
            app.dealer.state=state
            for op in ('wifi','scan'):
                assert (await api(data(op,mode='ap')))['error']=='busy'
            assert app.dealer.state==state
        app.dealer.state='idle'
        for mode in ('saved','forget','sta','auto','ap'):
            result=await api(data('wifi',mode=mode,ssid='Local',password='example1'))
            assert result['reboot'] and app.updating
            app.updating=False
            Path(loader.ROOT+'wifi.pending').unlink()
    app.live=True
    assert b'locked_only' in await request(ap,ip,'/update',{})
    print('PASS unlocked and locked scanning, new/saved networks, forget, idle and OTA guards')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        loader.ROOT=folder+'/'
        web.write_wifi(dict(saved=[['Local','example1']]),'wifi.json')
        asyncio.run(run())
