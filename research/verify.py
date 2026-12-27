"""只在本机临时启动官方演示，使用模拟数据测试三页。"""
import json
import runpy
import sys
import threading
import time
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
REPO = BASE.parent / 'phonebox'
CONFIG = json.loads((BASE/'panel.demo.json').read_text())
SHOTS = BASE/'shots'
WIDE, TALL = dict(width=792, height=360), dict(width=360, height=792)
QUICK = '--quick' in sys.argv
MOCK = """
;(() => {
  const demo = window.fetch;
  const start = Date.parse('2026-12-24T15:42:00+08:00');
  const event = (title, day, hour, minute, length, cal='重要安排') => {
    const t = new Date(2026,11,day,hour,minute).getTime();
    return {title, start:t, end:t+length*60000, location:null, allDay:false,
      calendar:cal, color:cal==='重要安排'?'#79d6be':'#98aace'};
  };
  const events = [event('版本出包',24,16,0,30),event('回归验证',24,17,0,30,'工作'),
      event('提交周报',25,16,30,15),event('迭代计划',28,10,0,30,'工作')];
  const limits = [
    {label:'5-hour',percent:32,windowSec:18000,resetsAt:start+102*60000},
    {label:'Weekly',percent:83,windowSec:604800,resetsAt:start+3*86400000+498*60000}];
  const json = data => new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json'}});
  window.fetch = async(input, init) => {
    const path = new URL(typeof input==='string'?input:input.url,location.href).pathname.split('/api/')[1];
    if (path && window.testOffline) throw new TypeError('模拟断网');
    if(path==='calendar') return json({updated:start-120000,events,errors:[]});
    if(path==='quotas') return json({providers:[{id:'codex',name:'Codex',plan:'',updatedAt:start-60000,
      source:'local',limits,extra:'',error:null}]});
    return demo(input, init);
  };
})();
"""

def verify(browser, url):
    results = {'浏览器':browser.version,'模拟视口':[WIDE,TALL], '测试':[]}
    def record(key, val=True):
        print(key, val, flush=True)
        results['测试'].append([key,val])
    errors, outside = [], []
    ctx = browser.new_context(viewport=WIDE, is_mobile=True, has_touch=True, locale='zh-CN',
                              timezone_id='Asia/Shanghai', device_scale_factor=2)
    def route(r):
        if not r.request.url.startswith(url+'/'):
            outside.append(r.request.url.split('/')[2])
            return r.abort()
        if r.request.url == url+'/demo.js':
            return r.fulfill(content_type='text/javascript',body=(REPO/'tools/pages/demo.js').read_text()+MOCK)
        r.continue_()
    ctx.route("**/*",route)
    p = ctx.new_page()
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.clock.install(time=datetime.fromisoformat('2026-12-24T15:42:00+08:00'))
    p.add_init_script("window.__demoOs='macos';window.testOffline=sessionStorage.getItem('down')==='1';localStorage.setItem('pb-demo-config',"+json.dumps(json.dumps(CONFIG))+");")
    def open_panel():
        p.goto(url+'/panel/', wait_until='load')
        p.evaluate("async()=>{window.panel=await import('/panel/main.js')}")
        p.wait_for_function("panel.online && panel.pages.length===3 && panel.D.quotas && panel.D.calendar",timeout=9000)
        p.wait_for_timeout(650)
    def page_id():
        return p.evaluate("panel.pages[panel.curPage]?.id")
    def shoot(name):
        p.screenshot(path=str(SHOTS/(name+'.png')),scale='css')
    def snapshot(name):
        key=page_id()
        assert key==name, (key, name)
        orient = 'wide' if p.viewport_size==WIDE else 'tall'
        sel = '#pager [data-id="'+key+'"]'
        loc=p.locator(sel).first
        print(orient,key,loc.inner_text().replace('\n',' '),flush=True)
        bounds=loc.evaluate("""a=>Array.from(a.querySelectorAll('[data-wid]')).map(e=>{
           const {x,y,right,bottom}=e.getBoundingClientRect();return [x,y,right,bottom].map(Math.round)
        })""")
        assert len(bounds)==len(next(g for g in CONFIG['pages'] if g['id']==key)['widgets']),bounds
        for i,(x,y,r,b) in enumerate(bounds):
            assert -2<=x<r<=p.viewport_size['width']+2 and -2<=y<b<=p.viewport_size['height']+2, bounds
            for X,Y,R,B in bounds[:i]:
                assert min(r,R)-max(x,X)<=1 or min(b,B)-max(y,Y)<=1,bounds
        p.wait_for_timeout(650)
        shoot(orient+'-'+name)
        record(orient+' / '+key+' 卡片边界与重叠检查',bounds)
    def post(endpoint,data):
        assert ctx.request.post(url+'/api/'+endpoint,data=data).ok
    cdp=ctx.new_cdp_session(p)
    def swipe(next_id,direction):
        size=p.viewport_size
        w,h=size['width'],size['height']
        for i in range(11):
            x=w*(.5+direction*(i/10-.5)*.69)
            cdp.send("Input.dispatchTouchEvent",{'type':'touchMove' if i else 'touchStart','touchPoints':[{'x':x,'y':h*.44}]})
            p.wait_for_timeout(22)
        cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        end=time.monotonic()
        p.wait_for_timeout(750)
        assert page_id()==next_id, (next_id,page_id())
        record(('右滑至 ' if direction>0 else '左滑至 ')+next_id)
        return end
    def rotate(size,expect):
        p.set_viewport_size(size)
        p.wait_for_timeout(720)
        assert page_id()==expect
        record('旋转保留 '+expect)
    open_panel()
    assert page_id()=='desk'
    assert p.evaluate("document.querySelector('[data-id=desk]').innerText.includes('—')")
    record('冷启动默认中页，空值占位')
    for key,value in [('wechat',3),('teams',2),('codex-24h','42.36M')]:
        post('push/'+key, {'value':value})
    p.wait_for_function("panel.D.push['codex-24h']?.data?.value==='42.36M'",timeout=6000)
    p.wait_for_timeout(250)
    snapshot('desk')
    swipe('usage',1)
    snapshot('usage')
    assert p.locator('.q-pct').all_text_contents()==['68%','17%']
    assert p.locator('.q-dial').nth(1).evaluate("e=>e.style.getPropertyValue('--qc')")=='var(--warn)'
    record('剩余额度 68% / 17%，周额度警示')
    rotate(TALL,'usage')
    snapshot('usage')
    swipe('desk',-1)
    snapshot('desk')
    swipe('plan',-1)
    snapshot('plan')
    rotate(WIDE,'plan')
    snapshot('plan')
    if QUICK: return
    post('notify',{'title':'Codex','text':'需要你确认','seconds':3,'sound':False,'vibrate':False})
    p.wait_for_selector('#toast.on',timeout=4500)
    assert page_id()=='plan' and '需要你确认' in p.locator('#toast').inner_text()
    p.wait_for_timeout(350)
    shoot('notice')
    p.wait_for_selector('#toast.on',state='hidden',timeout=5000)
    assert page_id()=='plan'
    record('模拟通知浮现并消失，保留日程页')
    swipe('desk',1)
    p.evaluate("window.testOffline=true")
    p.wait_for_function("panel.online===false && document.body.classList.contains('offline')",timeout=4000)
    p.wait_for_timeout(450)
    shoot('offline')
    assert p.locator('#offline').is_visible()
    offline_text=p.locator('#pager [data-id=desk]').first.inner_text()
    assert all(s in offline_text for s in ['版本出包','68%','17%','微信','Teams'.upper()])
    assert p.evaluate("panel.D.push.wechat.data.value===3")
    record('中断模拟接口，离线提示及首页文字',offline_text)
    p.evaluate("window.testOffline=false")
    p.wait_for_function("panel.online===true && !document.body.classList.contains('offline')",timeout=6000)
    post('push/wechat',{'value':4})
    p.wait_for_function("panel.D.push.wechat?.data?.value===4",timeout=5000)
    record('恢复后收到新角标')
    t0=swipe('usage',1)
    p.wait_for_function("panel.pages[panel.curPage]?.id==='desk'",timeout=35000)
    took=round(time.monotonic()-t0,2)
    record('空闲返回中页，实际经过秒数',took)
    assert 29<=took<33
    p.wait_for_timeout(700)
    swipe('plan',-1)
    p.locator('#dots .page-pause').tap(timeout=3000)
    p.wait_for_function('panel.pagePaused',timeout=2500)
    p.clock.fast_forward(35000)
    p.wait_for_timeout(1200)
    assert page_id()=='plan'
    record('暂停后快进 35 秒，仍在日程页')
    p.locator('#dots .page-pause').tap(timeout=3000)
    p.wait_for_function('!panel.pagePaused',timeout=2500)
    p.evaluate("Object.assign(panel.cfg.display,{rotationEnabled:true,rotationSec:5,touchGraceSec:0,minDwellSec:0})")
    p.wait_for_function("panel.pages[panel.curPage]?.id==='usage'",timeout=9000)
    p.evaluate("panel.cfg.display.rotationEnabled=false")
    record('临时启用自动轮播，日程页转至额度页')
    p.evaluate("""()=>{
       panel.cfg.display.finishToast=true;
       const emit=(sessions)=>window.onAgentStream('work', JSON.stringify({sessions}));
       const s={id:'codex:demo',tool:'codex',name:'Codex',status:'busy'};
       emit([s]);emit([{...s,status:'idle',codexCompletedAt:Date.now(),outcome:'completed'}]);
    }""")
    p.wait_for_function("document.querySelector('#toast.on')?.innerText.includes('Codex')",timeout=4000)
    record('模拟 Codex 完成状态帧',p.locator('#toast').inner_text())
    p.evaluate("""()=>{
       const emit=(sessions)=>window.onAgentStream('work', JSON.stringify({sessions}));
       const s={id:'claude:demo',tool:'claude',name:'Claude',status:'busy'};
       emit([s]);emit([{...s,status:'waiting',waitingFor:'需确认'}]);
    }""")
    p.wait_for_function("document.querySelector('#toast.on')?.innerText.includes('需确认')",timeout=4000)
    record('模拟 Claude 等待状态帧',p.locator('#toast').inner_text())
    p.evaluate("window.testOffline=true")
    p.wait_for_function("panel.online===false",timeout=4000)
    p.clock.fast_forward(302000)
    p.wait_for_function("panel.nightOn===true",timeout=4000)
    p.wait_for_timeout(900)
    shoot('night')
    p.evaluate("window.testOffline=false")
    p.wait_for_function("panel.online && !panel.nightOn",timeout=15000)
    record('断开快进 302 秒进入夜间时钟，恢复后退出')
    p.evaluate("sessionStorage.setItem('down','1')")
    p.reload(wait_until='load')
    p.evaluate("async()=>{window.panel=await import('/panel/main.js')}")
    p.wait_for_function("panel.online===false",timeout=4000)
    cold=p.evaluate("""()=>({pages:panel.pages.map(g=>g.id),quotas:!!panel.D.quotas,
     calendar:!!panel.D.calendar,badge:!!panel.D.push.wechat})""")
    record('断网重载的缓存情况',cold)
    assert cold['pages']==['usage','desk','plan'] and not any(cold[k] for k in ['quotas','calendar','badge'])
    p.evaluate("window.testOffline=false;sessionStorage.removeItem('down')")
    p.wait_for_function("panel.online && panel.D.quotas && panel.D.calendar",timeout=7500)
    record('断网重载后恢复额度与日程')
    record('页面异常',errors)
    record('拦截的外站域名',sorted(set(outside)))
    assert not errors
    (BASE/'result.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    ctx.close()

if __name__=='__main__':
    SHOTS.mkdir(exist_ok=True)
    sys.argv=sys.argv[:1]
    module=runpy.run_path(str(REPO/'tools/demo-server.py'))
    with ThreadingHTTPServer(('127.0.0.1',0),module['Handler']) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',headless=True)
                try: verify(browser,'http://127.0.0.1:'+str(server.server_port))
                finally: browser.close()
        finally: server.shutdown()
