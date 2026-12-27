"""Create an unsigned Orbit Lite application package with a SHA-256 checksum."""
import gzip
import hashlib
import sys
from pathlib import Path

FILES = ('deal_button.py','dealer.py','profiles.py','control.py','board.py',
         'web.py','main.py','ota.py','index.html','build.txt')
ROOT = Path(__file__).resolve().parent

def payload(name):
    data = (ROOT/name).read_bytes()
    if name == 'index.html':
        return gzip.compress(data, compresslevel=9, mtime=0)
    # Same size reduction as build.mjs. Keep the firmware below the existing OTA limit.
    if name.endswith('.py'):
        # One space per indentation level. The OTA tests compare parsed programs.
        return b''.join(line[(len(line)-len(line.lstrip(b' ')))*3//4:]
                        for line in data.splitlines(True) if line.strip() and not line.lstrip().startswith(b'#'))
    return data


def package(build):
    if not 0 < build < 1000000:
        raise ValueError('Build must be 1..999999')
    files = [payload(name) for name in FILES[:-1]] + [('%06d'%build).encode()]
    head = b'ORBIT128' + b''.join(len(data).to_bytes(4,'big') for data in files)
    body = head + b''.join(files)
    if not all(files) or not 1024 < len(body)+32 <= 150000:
        raise ValueError('Empty file or invalid package size')
    return body + hashlib.sha256(body).digest()

if __name__ == '__main__':
    if len(sys.argv) not in (2,3):
        raise SystemExit('python pack_update.py OUTPUT.dealer [BUILD]')
    data = package(int(sys.argv[2] if len(sys.argv)==3 else (ROOT/'build.txt').read_text()))
    Path(sys.argv[1]).write_bytes(data)
    print('Created',sys.argv[1],len(data))
