import asyncio, os, sys, tempfile, types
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
    latest=pack_update.package(20131)
    assert latest==(root/'docs/Orbit128-v2.1.31.dealer').read_bytes()
    older=(root/'docs/Orbit128-v2.1.30.dealer').read_bytes()
    for split in (0,18,48,320):
        await attempt(latest,20130,20131,split)
        await attempt(latest,20131,20131,split)
        await attempt(older,20131,20130,split)
        for i in (0,30,480,len(latest)-1):
            bad=bytearray(latest)
            bad[i]^=1
            await attempt(bytes(bad),20130,None,split)
        await attempt(latest[:-3],20130,None,split)
    print('PASS 32 OTA cases')
asyncio.run(test())
