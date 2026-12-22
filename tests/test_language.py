"""Optional UI test. Run with Playwright and Chrome installed, after node build.mjs."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import re

root = Path(__file__).resolve().parents[1]
build=int((root/'firmware/build.txt').read_text())
version=f'v{build//10000}.{build//100%100}.{build%100}'
cfg = dict(SPEED=-100, FEED_MS=390, BACK_SPEED=100, BACK_MS=70, LEAD_PCT=50,
           EDGE_FEED=0, EDGE_BACK=0, EDGE_LAST_FEED=0, EDGE_LAST_BACK=0, BRAKE_MS=60, SEQ_OFFSET=0, RETURN_DELAY_MS=0,
           CURVE=[], HOLD_MS=150,
           PARK=15, TURN_DPS=90, RETURN_DPS=150, ACCEL_MS=200, DECEL_MS=200,
           SETTLE_MS=100, SEATS=[15,60,105,150], EXTRA_FIRST=3, CARDS_EACH=13, DEAL_MODE=0)

def check_layout(p):
    assert p.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    overflow = p.evaluate("""() => [...document.querySelectorAll('button, #patterns span')].filter(
        el=>el.clientWidth && el.scrollWidth>el.clientWidth+2).map(el=>el.innerText)""")
    assert not overflow, overflow

def check(browser, site, languages, expected, width):
    page=browser.new_page(viewport={'width':width,'height':860})
    page.set_default_timeout(4000)
    issues=[]
    page.on('pageerror',lambda e:issues.append(str(e)))
    page.add_init_script(f"Object.defineProperty(navigator,'languages',{{get:()=>{languages!r}}})")
    status=dict(power=[0,0],servo=180)
    def route(req):
        if req.request.method=='GET':
            req.fulfill(path=root/site/'index.html', content_type='text/html')
            return
        op=req.request.post_data_json['op']
        assert op in ('status','sync','power'),op
        if op=='power':
            args=req.request.post_data_json
            assert args['cycle'] and args['standby']==3 and args['sleep']==127
            status['power']=[3,127]
        data=dict(build=build,state='idle',phase='idle',locked=True,rig='six',rev=1,
                  total=55,ip='192.0.2.1',done=0,tallies=[0]*4,piles=[15,60])
        if op=='sync':
            data.update(cfg=cfg,presets={},network=dict(ssid='Demo',mode='sta',
                        saved=['Demo','Lab'],boot_park=15,home='sent'))
        data.update(status)
        req.fulfill(json=data)
    page.route('https://orbit.test/**',route)
    page.goto('https://orbit.test/')
    assert 'Orbit Lite' in page.title() and 'Orbit Lite' in page.inner_text('.brand')
    assert not issues,issues
    assert page.locator('html').get_attribute('lang')==expected
    lang=page.locator('#language')
    lang.select_option('zh')
    assert '连接' in page.inner_text('body') or '发牌' in page.inner_text('body')
    page.reload()
    assert lang.input_value()=='zh'
    if site=='firmware':
        page.wait_for_selector('#places input',state='attached')
        assert page.locator('#n option').count()==6
        for n in ('5','6','4','5','4'):
            page.select_option('#n',n)
            page.click('[data-tab=tune]')
            slow = int(n)>4
            assert page.is_visible('#slowNote') == slow
            for key, base, applied in [('TURN_DPS',90,72),('RETURN_DPS',150,135),('ACCEL_MS',200,250),('DECEL_MS',200,250)]:
                for prefix in ('#','#r'):
                    assert page.is_disabled(prefix+key) == slow
                    assert page.input_value(prefix+key) == str(applied if slow else base)
            assert page.evaluate("config('save').RETURN_DPS") == 150
            assert page.evaluate("config('save').TURN_DPS") == 90
            check_layout(page)
            page.click('[data-tab=deal]')
        page.fill('#cards','19')
        page.select_option('#seatPick','2')
        page.click('[data-tab=device]')
        page.fill('#ssid','测试Network')
        page.fill('#pwd','test-only')
        lang.select_option('en')
        for id,val in [('cards','19'),('seatPick','2'),('ssid','测试Network'),('pwd','test-only')]:
            assert page.input_value('#'+id)==val
        for tab in ['device','seats','tune','deal']:
            page.click('[data-tab='+tab+']')
            assert not re.search(r'[\u4e00-\u9fff]',page.inner_text('body').replace('中文','')),page.inner_text('body')
            check_layout(page)
            if tab=='device':
                b, d, power = [page.locator(sel).bounding_box() for sel in
                               ('#useButton', '#gear270', '#powerPanel')]
                assert max(b['y']+b['height'], d['y']+d['height']) <= power['y']
                assert b['y'] < d['y'] if width < 768 else b['x'] < d['x']
                page.locator('#known .forget').first.click()
                assert 'Forget' in page.inner_text('#forgetName')
                page.click('#cancelForget')
                page.click('#ecoMin + button')
                assert page.input_value('#ecoMin')=='1'
                page.fill('#ecoMin','3')
                for value in ('', '2', '3', '3.5', '1441'):
                    page.fill('#sleepMin',value)
                    assert page.is_disabled('#savePower')
                page.fill('#sleepMin','127')
                page.once('dialog',lambda d:d.accept())
                page.click('#savePower')
                page.wait_for_function('s.power[1]===127')
            if tab=='tune':
                keys=['EDGE_FEED','EDGE_BACK','EDGE_LAST_FEED','EDGE_LAST_BACK']
                for k,value in zip(keys,[40,20,10,50]):
                    page.fill('#'+k,str(value))
                assert 'Feed 546 ms · Reverse 84 ms' in page.inner_text('#edgeInfo')
                assert 'Feed 429 ms · Reverse 105 ms' in page.inner_text('#lastInfo')
                assert 'eighth-to-last' in page.inner_text('#lastInfo')
                lang.select_option('zh')
                assert '倒数第 8 张' in page.inner_text('#lastInfo')
                lang.select_option('en')
                saved=page.evaluate("config('save')")
                assert [saved[k] for k in keys]==[40,20,10,50]
                assert len({page.get_attribute('#'+k,'aria-label') for k in keys})==4
                page.fill('#EDGE_LAST_BACK','5')
                assert '10 to 100' in page.inner_text('#lastInfo')
                page.fill('#EDGE_LAST_BACK','50')
                page.fill('#SEQ_OFFSET','-10')
                assert 'S1 opening 10° · Fast return 5°' in page.inner_text('#offsetInfo')
                assert page.input_value('#HOLD_MS')=='150'
                assert page.input_value('#BRAKE_MS')=='60'
                assert page.input_value('#RETURN_DELAY_MS')=='0'
        page.reload()
        page.wait_for_selector('#places input',state='attached')
        status.update(state='running',live=True,locked=False,phase='feed',shuffle=True,seat=1,
                      tallies=[1,1],done=2,turning=True)
        page.get_by_text('Shuffle · Pile 2 at 90°',exact=True).wait_for()
        assert page.inner_text('#start').strip()=='Pause'
        lang.select_option('zh')
        assert '洗牌' in page.inner_text('#now')
        lang.select_option('en')
        status.update(pending=True,stopping=True)
        page.get_by_text('Stopping after card',exact=True).wait_for()
        assert page.is_visible('#abort')
        check_layout(page)
        status.update(pending=False,stopping=False,shuffle=False,state='paused',phase='paused',turning=False)
        page.get_by_text('Resume',exact=True).wait_for()
    else:
        assert page.input_value('#version')==version
        assert version+'.dealer' in page.get_attribute('#download','href')
        page.select_option('#version','v2.1.42')
        lang.select_option('en')
        assert page.input_value('#version')=='v2.1.42'
        assert 'v2.1.42.dealer' in page.get_attribute('#download','href')
        assert not re.search(r'[\u4e00-\u9fff]',page.inner_text('body').replace('中文',''))
        check_layout(page)
    lang.select_option('auto')
    assert page.locator('html').get_attribute('lang')==expected
    assert not issues,issues
    page.close()

with sync_playwright() as pw:
    b=pw.chromium.launch(channel='chrome',headless=True)
    for site in ('firmware','docs'):
        for langs,expected,width in [(['zh-TW','en'],'zh-CN',320),(['en-US','zh'],'en',390),
                                    (['fr','zh-CN'],'zh-CN',768),(['de'],'en',1200)]:
            check(b,site,langs,expected,width)
            print('PASS',site,langs,width)
    b.close()
