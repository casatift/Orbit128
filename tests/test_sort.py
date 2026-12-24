"""Feed time ordering on an emulated board, with Chrome touch and mouse input."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
from test_drive import Control, DryBoard, Memory, Storage, root

initial = [[1,350,0],[2,350,3],[44,290,1],[77,294,1],[100,280,0]]
build = int((root/'build.txt').read_text())
def test(browser,width):
    touch=width<500
    db=Storage(Memory(s3_button=0))
    db.save(dict(CURVE=initial,FEED_MS=350))
    board=Control(db,DryBoard(),lambda a,b:a-b)
    errors=[]
    page=browser.new_page(viewport=dict(width=width,height=830),locale='zh-CN' if touch else 'en-US',has_touch=touch,is_mobile=touch)
    page.set_default_timeout(4000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    def serve(req):
        if req.request.method=='GET':
            req.fulfill(path=root/'index.html',content_type='text/html')
            return
        args=req.request.post_data_json
        assert args['op'] in ('sync','status','save')
        data=board.act(args,0)
        data.update(build=build,ip='192.0.2.1')
        if args['op']=='sync':
            data.update(network=dict(ssid='Test',mode='sta',saved=[],boot_park=15,home='restart'))
        req.fulfill(json=data)
    page.route('https://orbit.test/**',serve)
    page.goto('https://orbit.test/')
    p=page.evaluate
    def tune():
        page.wait_for_function('initialized')
        page.click('[data-tab=tune]')
        page.locator('#points').evaluate("el=>el.scrollIntoView({block:'center'})")
        assert p('document.documentElement.scrollWidth <= innerWidth')
    tune()
    assert p('rows')==initial
    cdp=page.context.new_cdp_session(page)
    def drag(i,j,cancel=False):
        handles=page.locator('#points .sort')
        def center(k):
            box=handles.nth(k).bounding_box()
            return box['x']+box['width']/2,box['y']+box['height']/2
        x,y=center(i)
        end=center(j)[1]
        def send(kind,pos):
            cdp.send('Input.dispatchTouchEvent',dict(type='touch'+kind,touchPoints=[] if pos is None else [dict(x=x,y=pos)]))
        if touch:
            send('Start',y)
            send('Move',(y+end)/2)
            send('Move',end)
        else:
            page.mouse.move(x,y)
            page.mouse.down()
            page.mouse.move(x,end,steps=5)
        page.wait_for_function('!!sorting')
        if touch:send('Cancel' if cancel else 'End',None)
        else:
            if cancel:p('sorting()')
            page.mouse.up()
        page.wait_for_function('!sorting')
        assert not p('document.querySelector(".lift")')
    def check(expected):
        full=[[a,expected[i],flag] for i,(a,_,flag) in enumerate(initial)]
        assert p('readRows()')==p('rows')==p("config('save').CURVE")==full,p('rows')
        assert p("config('save').FEED_MS")==expected[0]
        assert p('rows.map(r=>timing(r[0]))')==expected
        assert not errors,errors
    drag(2,0,True)
    assert not p('dirty')
    check([350,350,290,294,280])
    drag(2,0)
    check([290,350,350,294,280])
    assert p('dirty') and board.dealer.cfg.FEED_MS==350
    drag(1,4)
    check([290,350,294,280,350])
    page.locator('.sort').nth(4).press('ArrowUp')
    check([290,350,294,350,280])
    page.click('#tune .save')
    page.wait_for_function('!dirty && !busy')
    assert db.load().FEED_MS==290
    page.reload()
    tune()
    check([290,350,294,350,280])
    assert p('Array.from({length:108},(_,k)=>timing(k+1))')==[board.dealer.base_feed(i) for i in range(108)]
    if os.getenv('SORT_PREVIEW'):
        page.locator('#curve').screenshot(path=os.environ['SORT_PREVIEW']+'/sort'+str(width)+'.png')
    # Start with the five rows from the reported case. The user types 22
    # one digit at a time, temporarily duplicating 2. Keep focus throughout.
    original=[[1,350,0],[2,350,3],[44,290,1],[77,280,1],[100,294,0]]
    p('v=>{makeRows(v);changed()}',original)
    def add():
        button=page.locator('#addPoint')
        if touch:button.tap()
        else:button.click()
        assert p('document.activeElement.matches("#points .pt input:first-child")')
    add()
    page.keyboard.type('2')
    assert page.inner_text('#curveError') and page.is_disabled('#addPoint')
    assert not p("config('save')")
    page.keyboard.type('2')
    assert not page.inner_text('#curveError')
    assert p("document.activeElement===points.children[2].firstChild")
    assert p('rows.map(r=>r[0])')==[1,2,22,44,77,100]
    if touch:
        page.locator('.ms').nth(2).tap()
        page.locator('.ms').nth(2).fill('350')
    else:
        page.keyboard.press('Enter')
        page.keyboard.type('350')
    expected=original[:2]+[[22,350,0]]+original[2:]
    assert p('rows')==p("config('save').CURVE")==expected,p('rows')
    assert p('timing(22)')==350
    new=page.locator('#points .pt').nth(2)
    assert new.locator('input').last.is_enabled()
    if os.getenv('SORT_PREVIEW'):
        page.locator('#points').screenshot(path=os.environ['SORT_PREVIEW']+'/insert'+str(width)+'.png')
    drag(2,3)
    assert p('rows.map(r=>r[1])')==[350,350,290,350,280,294]
    drag(3,2)
    page.click('#tune .save')
    page.wait_for_function('!dirty && !busy')
    assert [list(row) for row in db.load().CURVE]==expected
    page.reload()
    tune()
    assert p('rows')==expected
    assert p('Array.from({length:108},(_,k)=>timing(k+1))')==[board.dealer.base_feed(i) for i in range(108)]
    page.locator('#points .pt').last.locator('input').first.fill('108')
    add()
    page.keyboard.type('65')
    assert p('rows.map(r=>r[0])')==[1,2,22,44,65,77,108]
    assert p("document.activeElement===points.children[4].firstChild")
    page.locator('#points .pt').nth(4).locator('button').last.click()
    assert p('rows.map(r=>r[0])')==[1,2,22,44,77,108]
    p("makeRows([[1,300,0],[2,330,0],[3,280,0],[4,200,0]]);$('cards').value=1;changed()")
    assert page.is_disabled('#addPoint')
    p("makeRows(Array.from({length:32},(_,i)=>[i+1,300,0]));$('cards').value=27;changed()")
    assert page.is_disabled('#addPoint')
    p('v=>{makeRows(v);changed()}',original)
    print('PASS',width,'insert #22 / 350 ms, duplicate, focus, flags, persistence, final card, delete and limits',flush=True)
    page.locator('#points .pt').nth(1).locator('input').first.fill('1')
    assert page.locator('.sort').first.is_disabled()
    page.locator('#points .pt').nth(1).locator('input').first.fill('2')
    assert not page.locator('.sort').first.is_disabled()
    p("makeRows([[1,300,0]]);changed()")
    assert not page.locator('.sort').first.is_visible()
    page.click('#addPoint')
    assert page.locator('.sort').first.is_visible()
    p("s.state='running';render()")
    assert page.locator('.sort').first.is_disabled()
    assert not errors,errors
    page.close()
    print('PASS',width,'touch' if touch else 'mouse','reorder, cancel, keys, persistence, curve and guards',flush=True)

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True)
        for w in [390,320,768,1200]:
            test(browser,w)
        browser.close()
