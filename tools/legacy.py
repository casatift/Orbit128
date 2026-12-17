"""Wrap this source tree once for a 2.1.29 board using its original update key."""
import sys
import hmac
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'firmware'))
from pack_update import package, ROOT

def legacy(key):
    if len(key)!=32:
        raise ValueError('Expected a 32-byte legacy key')
    data=package(int((ROOT/'build.txt').read_text()))
    payload=b'DEALER21'+data[8:-32]
    return payload+hmac.digest(key,payload,'sha256')

if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('python tools/legacy.py OLD_KEY OUTPUT.dealer')
    Path(sys.argv[2]).write_bytes(legacy(Path(sys.argv[1]).read_bytes()))
