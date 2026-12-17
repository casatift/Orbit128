import os, sys, gc, machine

ROOT = '/dealer/'

def flag(name, default):
    try:
        with open(ROOT + name) as f:
            return f.read().strip()
    except OSError:
        return default

def mark(name, value):
    with open(ROOT + 'mark.tmp','w') as f:
        f.write(value)
    os.rename(ROOT+'mark.tmp', ROOT+name)

def ready():
    global trial
    if trial:
        mark('slot',slot)
        trial = False

def start():
    global trial, slot, folder
    slot = flag('slot','a')
    pending = flag('next','')
    trial = pending in ('a','b') and pending != slot
    if trial:
        os.remove(ROOT+'next')
        slot = pending
    folder = ROOT+slot+'/'
    sys.path.insert(0,folder)
    gc.collect()
    try:
        import main
        main.start()
    except Exception as e:
        sys.print_exception(e)
        if trial:
            machine.reset()
