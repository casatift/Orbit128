"""Optional UI test. Run with Playwright and Chrome installed, after node build.mjs."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import re

root = Path(__file__).resolve().parents[1]
build=int((root/'firmware/build.txt').read_text())
version=f'v{build//10000}.{build//100%100}.{build%100}'
cfg = dict(SPEED=-100, FEED_MS=390, BACK_SPEED=100, BACK_MS=70, LEAD_PCT=50,
           FIRST_FEED=1, FINAL_FEED=0, VOLT_PCT=0, BRAKE_MS=60, SEQ_OFFSET=0, RETURN_DELAY_MS=0,
           CURVE=[], HOLD_MS=150, ROUND_BACK=0,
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
    requests=[]
    status=dict(power=[0,0],servo=180)
    def route(req):
        if req.request.method=='GET':
            req.fulfill(path=root/site/'index.html', content_type='text/html')
            return
        op=req.request.post_data_json['op']
        if op=='scan':
            req.fulfill(json={'networks':[['Test-Network',-45,True]]})
            return
        if op=='wifi':
            assert status['live'] and 'relock' not in req.request.post_data_json
            requests.append(req.request.post_data_json['mode'])
            req.fulfill(json={'reboot':True})
            return
        assert op in ('status','sync','power'),op
        if op=='power':
            args=req.request.post_data_json
            assert args['cycle'] and args['standby']==3 and args['sleep']==127
            status['power']=[3,127]
        data=dict(build=build,state='idle',phase='idle',locked=True,rig='six',rev=1,
                  total=55,ip='192.0.2.1',done=0,tallies=[0]*4,piles=[15,45])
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
                assert 'Forget' in page.inner_text('#psHead')
                page.click('.panel .manage')
                page.click('#ecoMin + button')
                assert page.input_value('#ecoMin')=='1'
                page.fill('#ecoMin','3')
                for value in ('', '2', '3', '3.5', '1441'):
                    page.fill('#sleepMin',value)
                    assert page.is_disabled('#savePower')
                page.fill('#sleepMin','127')
                page.click('#savePower')
                page.click('#acceptAction')
                page.wait_for_function('s.power[1]===127')
            if tab=='tune':
                assert 'Calibrate with a fully charged battery.' in page.inner_text('#curve')
                assert page.input_value('#VOLT_PCT')=='0'
                for value in ('', '-1', '1.5', '31'):
                    page.fill('#VOLT_PCT',value)
                    assert not page.evaluate("config('probe') || config('save')")
                page.fill('#VOLT_PCT','10')
                assert page.input_value('#rVOLT_PCT')=='10'
                assert page.evaluate("config('probe').VOLT_PCT")==10
                assert page.evaluate("config('save').FEED_MS")==390
                assert page.inner_text('#readMs')=='390 → 429 ms'
                assert 'Test feed 429 ms, reverse 77 ms' in page.inner_text('#voltInfo')
                assert 'feed 165 ms, reverse 110 ms, then wait 100 ms' in page.inner_text('#preInfo')
                page.press('#rVOLT_PCT','End')
                assert page.evaluate("config('save').VOLT_PCT")==30
                page.press('#rVOLT_PCT','Home')
                assert page.inner_text('#readMs')=='390 ms'
                switch=page.locator('#ROUND_BACK')
                assert not switch.is_checked() and page.evaluate("config('save').ROUND_BACK")==0
                switch.check()
                assert page.evaluate("config('save').ROUND_BACK")==1
                page.fill('#BACK_MS','95')
                assert '143 ms' in page.inner_text('#roundInfo')
                first=page.locator('#FIRST_FEED')
                assert first.is_checked() and page.evaluate("config('save').FIRST_FEED")==1
                assert 'feed 150 ms, reverse 100 ms, then wait 100 ms' in page.inner_text('#preInfo')
                first.uncheck()
                assert page.evaluate("config('save').FIRST_FEED")==0
                assert page.locator('[id^=EDGE_]').count()==0
                final=page.locator('#FINAL_FEED')
                assert not final.is_checked() and page.evaluate("config('save').FINAL_FEED")==0
                final.check()
                assert page.evaluate("config('save').FINAL_FEED")==1
                assert 'Feed 780 ms × 3 · Reverse 143 ms × 2' in page.inner_text('#finalInfo')
                page.fill('#BACK_MS','0')
                assert 'Reverse off' in page.inner_text('#finalInfo')
                assert 'card 1 directly' in page.inner_text('#preInfo')
                first.check()
                page.fill('#BACK_MS','70')
                switch.uncheck()
                assert 'Reverse 70 ms × 2' in page.inner_text('#finalInfo')
                lang.select_option('zh')
                assert '请在满电情况下进行调校' in page.inner_text('#curve')
                assert '电压补偿' in page.inner_text('#motor')
                assert '首牌增强模式' in page.inner_text('#firstRow')
                assert '末尾加强送牌' in page.inner_text('#finalRow')
                assert '送 780 ms × 3' in page.inner_text('#finalInfo') and '最后不退' in page.inner_text('#finalInfo')
                lang.select_option('en')
                page.fill('#SEQ_OFFSET','10')
                assert 'S1 opening 20° · Fast return 25°' in page.inner_text('#offsetInfo')
                assert page.evaluate("config('save').SEQ_OFFSET")==10
                assert page.input_value('#rSEQ_OFFSET')=='10'
                page.fill('#SEQ_OFFSET','-10')
                assert 'S1 opening 10° · Fast return 5°' in page.inner_text('#offsetInfo')
                assert page.input_value('#HOLD_MS')=='150'
                assert page.input_value('#BRAKE_MS')=='60'
                assert page.input_value('#RETURN_DELAY_MS')=='0'
        page.reload()
        page.wait_for_selector('#places input',state='attached')
        status.update(live=True,locked=False)
        for mode in ('sta','saved','forget'):
            page.reload()
            page.wait_for_selector('#places input',state='attached')
            page.click('[data-tab=device]')
            assert page.is_disabled('#ota') and page.is_enabled('#wifi')
            if mode=='sta':
                page.click('#drop')
                page.click('#net0')
                assert page.input_value('#ssid')=='Test-Network'
                page.fill('#pwd','local-test')
                page.click('#wifi')
                page.click('#acceptAction')
            else:
                page.click('#known .forget' if mode=='forget' else '#known button:not(.forget)')
                assert 'lock' not in page.inner_text('#questionText').lower()
                page.click('#acceptAction')
            page.wait_for_selector('#reboot')
            assert requests[-1]==mode
        page.reload()
        page.wait_for_selector('#places input',state='attached')
        status.update(state='running',live=True,locked=False,phase='feed',shuffle=True,seat=1,
                      tallies=[1,1],done=2,turning=True)
        page.get_by_text('Shuffle · Pile 2 at 60°',exact=True).wait_for()
        assert page.inner_text('#start').strip()=='Pause'
        lang.select_option('zh')
        assert '洗牌 · 2 号位 60°' in page.inner_text('#now')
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
