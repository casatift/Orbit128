import ast, asyncio, os, sys, tempfile, types
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'firmware'))
sys.modules['machine']=types.SimpleNamespace()
import loader, ota, pack_update

async def attempt(data, current, ok, split):
    with tempfile.TemporaryDirectory() as folder:
        loader.ROOT=folder+'/'
        loader.slot='a'
        stream=asyncio.StreamReader()
        stream.feed_data(data[split:])
        stream.feed_eof()
        try:
            build=await ota.receive(stream,data[:split],len(data),current)
        except ValueError as err:
            assert not ok and str(err) in ('checksum','length','format'),err
            assert not loader.flag('next','')
            return
        assert ok and build==ok and loader.flag('next','')=='b'
        assert int(Path(folder,'b','build.txt').read_text())==ok

async def test():
    build=(root/'firmware/build.txt').read_text().strip()
    current=int(build)
    def package(code):
        version='.'.join(str(int(code[i:i+2])) for i in (0,2,4))
        brand='OrbitLite' if int(code)>=20154 else 'Orbit128'
        return (root/f'docs/{brand}-v{version}.dealer').read_bytes()
    for name in pack_update.FILES:
        if name.endswith('.py'):
            original = (root/'firmware'/name).read_bytes()
            packed = pack_update.payload(name)
            assert ast.dump(ast.parse(original)) == ast.dump(ast.parse(packed)), name
    latest=pack_update.package(current)
    assert latest==package(build)
    previous={int(code):package(code) for code in ('020172','020171','020170','020169','020168','020167','020166','020165','020164','020163','020162','020161','020160','020159','020154','020150','020142','020136','020135','020132','020131','020130')}
    for split in (0,18,48,320):
        await attempt(latest,current,current,split)
        for old,data in previous.items():
            await attempt(latest,old,current,split)
            await attempt(data,current,old,split)
        for i in (0,30,480,len(latest)-1):
            bad=bytearray(latest)
            bad[i]^=1
            await attempt(bytes(bad),20130,None,split)
        await attempt(latest[:-3],20130,None,split)
    print('PASS',4*(6+2*len(previous)),'OTA cases')
asyncio.run(test())
