import os, hashlib, loader, gc

FILES = ('deal_button.py','dealer.py','profiles.py','control.py','board.py',
         'web.py','main.py','ota.py','index.html','build.txt')

async def receive(reader, first, size, current):
    if not 1024 < size <= 150000:
        raise ValueError('size')
    dest = 'b' if loader.slot=='a' else 'a'
    root = loader.ROOT + dest + '/'
    if dest not in os.listdir(loader.ROOT):
        os.mkdir(root[:-1])
    if loader.flag('next',''):
        raise ValueError('busy')
    n = 8+4*len(FILES)
    if len(first)<n:
        first += await reader.readexactly(n-len(first))
    head, buf = first[:n], first[n:]
    if head[:8]!=b'ORBIT128':
        raise ValueError('format')
    lengths = [int.from_bytes(head[i:i+4],'big') for i in range(8,n,4)]
    if n+sum(lengths)+32!=size or min(lengths)<1 or lengths[-1]!=6:
        raise ValueError('length')
    gc.collect()
    for name, count in zip(FILES,lengths):
        with open(root+name,'wb') as f:
            while count:
                if not buf:
                    buf = await reader.readexactly(min(1024,count))
                chunk = buf[:count]
                if f.write(chunk)!=len(chunk):
                    raise OSError('write')
                count -= len(chunk)
                buf = buf[len(chunk):]
    tag = buf + (await reader.readexactly(32-len(buf)) if len(buf)<32 else b'')
    h = hashlib.sha256()
    h.update(head)
    for name,count in zip(FILES,lengths):
        if os.stat(root+name)[6]!=count:
            raise ValueError('readback')
        with open(root+name,'rb') as f:
            while True:
                block=f.read(1024)
                if not block:
                    break
                h.update(block)
    gc.collect()
    if tag != h.digest():
        raise ValueError('checksum')
    with open(root+'build.txt') as f:
        raw=f.read()
    if len(raw)!=6 or not raw.isdigit() or int(raw)==0:
        raise ValueError('version')
    build=int(raw)
    loader.mark('next',dest)
    return build
