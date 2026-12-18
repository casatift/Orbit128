"""Optional UI test. Run with Playwright and Chrome installed, after node build.mjs."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import re

root = Path(__file__).resolve().parents[1]
cfg = dict(SPEED=-100, FEED_MS=390, BACK_SPEED=100, BACK_MS=70, LEAD_PCT=50,
           PARK=10, TURN_DPS=90, RETURN_DPS=90, ACCEL_MS=200, DECEL_MS=200,
           SETTLE_MS=100, SEATS=[10,55,100,145], EXTRA_FIRST=3, CARDS_EACH=13, DEAL_MODE=0)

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
    status={}
    def route(req):
        if req.request.method=='GET':
            req.fulfill(path=root/site/'index.html', content_type='text/html')
            return
        op=req.request.post_data_json['op']
        assert op in ('status','sync'),op
        data=dict(build=20136,state='idle',phase='idle',locked=True,rig='six',rev=1,
                  total=55,ip='192.0.2.1',done=0,tallies=[0]*4,piles=[10,55])
        if op=='sync':
            data.update(cfg=cfg,presets={},network=dict(ssid='Demo',mode='sta',
                        saved=['Demo','Lab'],boot_park=10,home='sent'))
        data.update(status)
        req.fulfill(json=data)
    page.route('https://orbit.test/**',route)
    page.goto('https://orbit.test/')
    assert not issues,issues
    assert page.locator('html').get_attribute('lang')==expected
    lang=page.locator('#language')
    lang.select_option('zh')
    assert '连接' in page.inner_text('body') or '发牌' in page.inner_text('body')
    page.reload()
    assert lang.input_value()=='zh'
    if site=='firmware':
        page.wait_for_selector('#places input',state='attached')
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
                page.locator('#known .forget').first.click()
                assert 'Forget' in page.inner_text('#forgetName')
                page.click('#cancelForget')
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
        page.select_option('#version','v2.1.35')
        lang.select_option('en')
        assert page.input_value('#version')=='v2.1.35'
        assert 'v2.1.35.dealer' in page.get_attribute('#download','href')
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
