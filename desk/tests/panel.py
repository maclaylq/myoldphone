"""本地加载上游面板和工作屏，模拟网络及触屏，输出截图只用虚构数据。"""
from datetime import datetime
import sys
import tempfile
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from build import assets, OUT
from sources import Sources

URL = 'https://appassets.androidplatform.net'
WIDE = {'width':780,'height':360}
TALL = {'width':360,'height':780}
SHOTS = OUT/"shots"
SHOTS.mkdir(parents=True,exist_ok=True)
NOW = datetime.fromisoformat('2026-12-24T15:42:00+08:00')
T = int(NOW.timestamp()*1000)
state = {'locked':False,'usage':{'tokens':42360000, 'windows':{
    '300':{'left':68,'reset':T+6120000},'10080':{'left':17,'reset':T+235020000}},
    'observed':T-60000,'completed':0},'badges':{'wx':'3','teams':'2'},'events':[
    dict(title=title,start=T+delta*60000,end=T+(delta+30)*60000,allDay=False)
    for title,delta in [('版本出包',18),('回归验证',78),('提交周报',1488),('迭代计划',5700)]]}

def run(browser,root):
    frames = [state]
    outside,errors,calls = [],[],[]
    def route(r):
        url = r.request.url
        if not url.startswith(URL+'/'):
            outside.append(url.split('/')[2])
            return r.abort()
        if url == URL+'/snapshot':
            calls.append(time.monotonic())
            if frames[0] is None:
                return r.fulfill(status=503,body='')
            return r.fulfill(json=frames[0])
        target = root/url[len(URL)+1:].split('?')[0]
        return r.fulfill(path=target) if target.is_file() else r.fulfill(status=404,body='')
    ctx=browser.new_context(viewport=WIDE,is_mobile=True,has_touch=True,locale='zh-CN',
        timezone_id='Asia/Shanghai',device_scale_factor=2)
    ctx.route("**/*",route)
    p=ctx.new_page()
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.clock.install(time=NOW)
    def open_panel():
        p.goto(URL+'/panel/index.html',wait_until='load')
        p.evaluate("async()=>{window.panel=await import('./main.js')}")
        p.wait_for_timeout(900)
        assert not errors,errors
    def current():
        return p.evaluate('panel.pages[panel.curPage]?.id')
    def shoot(name):
        p.wait_for_timeout(400)
        p.screenshot(path=SHOTS/(name+'.png'),scale='css')
    def shot(name):
        assert current()==name,current()
        orient = 'wide' if p.viewport_size==WIDE else 'tall'
        shoot(orient+'-'+name)
        sec=p.locator('#pager [data-id='+name+']').first
        bad=sec.evaluate('''s=>Array.from(s.querySelectorAll('.ds')).filter(el=>{
          let b=el.getBoundingClientRect();
          return b.left<0 || b.right>innerWidth+1 || b.top<0 || b.bottom>innerHeight+1 ||
            el.scrollWidth > el.clientWidth+1 || el.scrollHeight > el.clientHeight+1
        }).map(el=>el.className)''')
        print(orient,name,'越界',bad,flush=True)
        assert not bad,bad
    cdp=ctx.new_cdp_session(p)
    def swipe(dest,sign):
        w,h=p.viewport_size.values()
        for i in range(11):
            cdp.send('Input.dispatchTouchEvent',{'type':'touchMove' if i else 'touchStart',
               'touchPoints':[{'x':w*(.5+sign*(i/10-.5)*.72),'y':h*.45}]})
            p.wait_for_timeout(21)
        cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        p.wait_for_timeout(720)
        assert current()==dest,current()
    def advance(ms=7500):
        p.clock.fast_forward(ms)
        p.wait_for_timeout(720)
    def move(name):
        p.evaluate('name=>panel.goPage(panel.pages.findIndex(p=>p.id===name),true)',name)
        p.wait_for_timeout(400)
    open_panel()
    assert p.evaluate('panel.online && panel.pages.length===3')
    assert p.evaluate('''async () => {
        await document.fonts.ready;
        const image = new Image();
        image.src = 'desk-media/eva.jpg';
        await image.decode();
        return image.naturalWidth > 1000 &&
            getComputedStyle(document.querySelector('#pager')).backgroundImage.includes('eva.jpg') &&
            Array.from(document.fonts).some(f => f.family==='Oxanium' && f.status==='loaded');
    }''')
    print('本地壁纸与数字字体加载通过',flush=True)
    shot('desk')
    swipe('usage',1)
    shot('usage')
    assert p.locator('.ds-line b').all_text_contents()==['68%','17%']
    assert p.locator('.ds-limit.ds-amber').count()==1
    p.set_viewport_size(TALL)
    p.wait_for_timeout(580)
    shot('usage')
    swipe('desk',-1)
    shot('desk')
    swipe('plan',-1)
    shot('plan')
    assert '迭代计划' not in p.locator('.ds-week').inner_text()
    p.set_viewport_size(WIDE)
    p.wait_for_timeout(600)
    shot('plan')
    if '--quick' in sys.argv: return
    key, sheet = p.locator('#ds-wallkey'), p.locator('#ds-chooser')
    key.tap()
    assert sheet.is_visible() and p.evaluate('panel.pagePaused')
    assert sheet.locator('[data-wall]').count()==6
    advance(32000)
    assert current()=='plan' and sheet.is_visible()
    p.set_viewport_size(TALL)
    p.wait_for_timeout(600)
    sheet.locator('[data-wall=mars]').tap()
    assert not sheet.is_visible() and not p.evaluate('panel.pagePaused')
    assert current()=='plan' and p.evaluate('document.body.dataset.deskWall')=='mars'
    p.evaluate('panel.setPagePaused(true)')
    key.tap()
    assert p.evaluate('window.deskCloseWallpaper()')
    assert not p.evaluate('window.deskCloseWallpaper()')
    assert p.evaluate('panel.pagePaused') and not sheet.is_visible()
    p.evaluate('panel.setPagePaused(false)')
    p.set_viewport_size(WIDE)
    open_panel()
    assert p.evaluate('document.body.dataset.deskWall')=='mars'
    key.tap()
    assert sheet.locator('[data-wall=mars]').get_attribute('aria-pressed')=='true'
    p.keyboard.press('Escape')
    assert not sheet.is_visible() and not p.evaluate('panel.pagePaused')
    key.tap()
    sheet.locator('[data-wall=eva]').tap()
    move('plan')
    print('换图时留页、旋转、返回、固定、重新打开和选中标记通过',flush=True)
    frames[0] = dict(state,badges={'wx':'99+','teams':'4'})
    advance()
    shoot('notice')
    assert current()=='plan'
    assert '微信 99+' in p.locator('body').inner_text()
    advance(5000)
    assert current()=='plan'
    p.evaluate('panel.setPagePaused(true)')
    advance(32000)
    assert current()=='plan'
    p.evaluate('panel.setPagePaused(false)')
    advance(32000)
    p.wait_for_timeout(700)
    assert current()=='desk'
    print('合并提醒、原页恢复、固定、空闲回首页通过',flush=True)
    frames[0] = {**state,'events':None,'badges':{'wx':'','teams':''},
        'usage':dict(state['usage'],tokens=206350000,windows={'10080':{'left':99,'reset':T+93500000}})}
    advance()
    shoot('no-calendar')
    move('plan')
    p.locator('.ds-receiver [data-tab=plan]').click()
    assert p.locator('.ds-week .cal .today').count()==1
    shoot('month')
    p.locator('.ds-week .cal-nav').last.click()
    assert p.locator('.ds-week .cal-month.away').count()==1
    p.locator('.ds-week .cal-month').click()
    assert p.locator('.ds-week .cal .today').count()==1
    move('usage')
    assert '未提供' in p.locator('.ds-quota').inner_text()
    assert '206.35M' in p.locator('.ds-usage').inner_text()
    shoot('weekly-only')
    frames[0]=None
    advance()
    assert not p.evaluate('panel.online')
    shoot('offline')
    p.reload()
    p.wait_for_timeout(700)
    p.evaluate("async()=>{window.panel=await import('./main.js')}")
    assert '206.35M' in p.locator('.ds-focus').inner_text()
    key.tap()
    assert sheet.is_visible()
    advance(305000)
    assert p.evaluate('panel.nightOn')
    assert p.evaluate("document.querySelector('#ds-chooser').hidden")
    assert not p.locator('#ds-wallkey').is_visible()
    assert p.evaluate("getComputedStyle(document.querySelector('#pager')).backgroundImage==='none'")
    shoot('night')
    frames[0]=dict(locked=True)
    advance(13000)
    assert p.locator('#desk-lock').is_visible()
    assert not p.locator('#ds-wallkey').is_visible()
    assert p.evaluate("getComputedStyle(document.querySelector('#pager')).backgroundImage==='none'")
    assert '206.35' not in p.evaluate('localStorage.getItem("desk-v1")')
    shoot('locked')
    frames[0]=state
    advance(13000)
    assert p.evaluate('panel.online && !panel.nightOn')
    assert not p.locator('#desk-lock').is_visible()
    assert p.evaluate("getComputedStyle(document.querySelector('#pager')).backgroundImage.includes('eva.jpg')")
    assert '版本出包' in p.locator('.ds-focus').inner_text()
    print('单周额度、离线重开、失联时钟、锁屏屏蔽和重连通过',flush=True)
    frames[0] = dict(state,claude={'waiting':1,'completed':0})
    advance()
    assert '待处理' in p.locator('.ds-focus').inner_text()
    frames[0] = dict(state,usage=dict(state['usage'],windows={'300':{'left':3,'reset':T+1000}}))
    move('usage')
    advance()
    assert '待刷新' in p.locator('.ds-quota').inner_text()
    assert '100%' not in p.locator('.ds-quota').inner_text()
    print('等待人工处理、过期不推算额度通过',flush=True)
    frames[0]=Sources().snapshot()
    advance(13000)
    u = frames[0].get('usage',{})
    if u.get('tokens') is not None:
        amount = f"{u['tokens']/1000000:.2f}M"
        move('usage')
        assert amount in p.locator('.ds-usage').inner_text()
        print('真实本机统计渲染一致',flush=True)
    assert not outside and not errors,(outside,errors)
    ctx.close()
    print('未发出外部请求，无未捕获网页异常',flush=True)

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temp,sync_playwright() as play:
        root=Path(temp)
        assets(root)
        browser=play.chromium.launch(channel='chrome',headless=True)
        run(browser,root)
        browser.close()
