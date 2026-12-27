"""Test the packaged web UI offline, including browsers with native dialogs blocked."""
from pathlib import Path
import gzip, re, struct, sys, types
from playwright.sync_api import sync_playwright
from test_defaults import Pin, ADC, SimBoard, Memory, boot
sys.modules['machine']=types.SimpleNamespace(Pin=Pin,ADC=ADC,PWM=None,Timer=None)
sys.modules['motors']=types.SimpleNamespace(PERIOD=20,MotorsController=types.SimpleNamespace(motors_period_cb=True))
import board
board.Board=SimBoard
root=Path(__file__).resolve().parents[1]
build=int((root/'firmware/build.txt').read_text())
pkg=(root/f'docs/OrbitLite-v{build//10000}.{build//100%100}.{build%100}.dealer').read_bytes()
lens=struct.unpack('>10I',pkg[8:48])
pos=48+sum(lens[:8])
html=gzip.decompress(pkg[pos:pos+lens[8]])
assert html==(root/'firmware/index.html').read_bytes()
assert not re.search(rb'\b(alert|confirm|prompt|showModal)\s*\(|<dialog',html)
url='http://orbit.test/'

def run(b,restricted,width,lang):
    app=boot(Memory())
    p=b.new_page(viewport={'width':width,'height':800},locale=lang,has_touch=True,is_mobile=True)
    p.set_default_timeout(3400)
    errors=[];requests=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    def dialog(d):
        errors.append('native '+d.type)
        d.dismiss()
    p.on('dialog',dialog)
    def serve(req):
        if req.request.url==url+'portal':
            req.fulfill(content_type='text/html',body='<meta name="viewport" content="width=device-width"><style>body{margin:0}iframe{width:100%;height:100%;border:0}</style><iframe sandbox="allow-scripts allow-same-origin" src="/"></iframe>')
        elif req.request.url==url:req.fulfill(content_type='text/html',body=html)
        elif req.request.url==url+'api':
            a=req.request.post_data_json
            op=a['op']
            if op not in ('sync','status'):requests.append(a)
            if op=='scan':
                req.fulfill(json={'networks':[['Test 2.4G',-55,True]]})
                return
            if op in ('wifi','relock'):
                req.fulfill(json={'reboot':True})
                return
            assert op in ('arm','status','sync','servo')
            data=app.act(a,100)
            data.update(build=build,ip='192.0.2.1')
            if op=='sync':
                data.update(bank=[[],-1,False],network=dict(ssid='Demo',mode='ap',saved=['Lab'],boot_park=15,home='off'))
            req.fulfill(json=data)
        elif req.request.url==url+'update':
            assert req.request.post_data_buffer==pkg
            requests.append({'op':'ota'})
            req.fulfill(json={'build':build})
        else:req.abort()
    p.route('**/*',serve)
    p.goto(url+('portal' if restricted else ''))
    def ready():
        frame=p.frames[-1]
        frame.wait_for_function('initialized')
        return frame
    f=ready()
    def tap(sel):f.locator(sel).tap()
    def cancel():
        assert f.is_visible('#acceptAction')
        tap('.panel .manage')
        assert not f.is_visible('.panel')
    def checked():
        assert f.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors,errors
    tap('#arm')
    assert '15°' in f.inner_text('#questionText')
    checked()
    cancel()
    assert not requests and not app.live
    tap('#arm')
    f.evaluate('s.can_arm=false;render()')
    assert f.is_disabled('#acceptAction') and 'S3' in f.inner_text('#acceptAction')
    f.evaluate('s.can_arm=true;render()')
    assert f.is_enabled('#acceptAction')
    f.evaluate('s.serial++;render()')
    assert not f.is_visible('.panel') and not requests
    p.reload();f=ready()
    tap('[data-tab=device]')
    tap('#gear270')
    cancel()
    assert not f.is_checked('#gear270')
    f.set_input_files('#file',dict(name='test.dealer',mimeType='application/octet-stream',buffer=pkg))
    tap('#ota')
    cancel()
    assert not requests
    tap('#ota');tap('#acceptAction')
    f.wait_for_selector('#reboot')
    assert requests.pop()['op']=='ota'
    for mode in ['sta','saved','forget']:
        p.reload();f=ready()
        tap('[data-tab=device]')
        if mode=='sta':
            tap('#drop');tap('#net0')
            assert f.input_value('#ssid')=='Test 2.4G'
            f.fill('#pwd','test-only')
            sel='#wifi'
        else:sel='#known .forget' if mode=='forget' else '#known button:not(.forget)'
        tap(sel)
        assert 'test-only' not in f.inner_text('.panel')
        cancel()
        assert not any(a['op']=='wifi' for a in requests)
        tap(sel)
        checked()
        tap('#acceptAction')
        f.wait_for_selector('#reboot')
        r=requests.pop()
        assert r['op']=='wifi' and r['mode']==mode
        assert (r.get('password')=='test-only' and r['ssid']=='Test 2.4G') if mode=='sta' else ('password' not in r and r['ssid']=='Lab')
    p.reload();f=ready()
    tap('#arm')
    f.locator('#acceptAction').evaluate('b=>{b.click();b.click()}')
    f.wait_for_function('s.live===true')
    assert sum(a['op']=='arm' for a in requests)==1
    tap('#arm');cancel()
    tap('#arm');tap('#acceptAction')
    f.wait_for_selector('#reboot')
    assert requests[-1]['op']=='relock'
    checked()
    print('PASS mobile',width,lang,'restricted' if restricted else 'standard','unlock lock cancel stale S3 double tap Wi-Fi OTA drive')
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',headless=True)
        for width,lang in [(320,'zh-CN'),(390,'en-US'),(430,'zh-CN')]:
            for restricted in (True,False):run(b,restricted,width,lang)
        b.close()
