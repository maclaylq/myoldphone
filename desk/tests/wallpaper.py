"""使用受控时钟、离线样图和无音轨测试片，检查轮换、缓存和视频生命周期。"""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import sync_playwright
from panel import URL, WIDE, TALL, assets, state

SAMPLES=Path(__file__).with_name('wall-samples')
DAY=datetime.fromisoformat('2026-12-27T23:59:30+08:00')


def verify(browser,root):
    assets(root)
    with (root/'panel/layout.js').open('a') as layout:
        layout.write('window.deskLayout.night.enabled=false;window.deskLayout.display.idleDimMin=0;')
    clip=root/'silent.mp4'
    subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-f','lavfi','-i',
                    'testsrc2=size=640x360:rate=24:duration=1.2','-an','-c:v','libx264',
                    '-pix_fmt','yuv420p',str(clip)],check=True)
    cards=json.loads((SAMPLES/'bizhihui.json').read_text())
    sample=SAMPLES/cards['23606']['file']
    errors,requests=[],[]
    online=True
    def route(r):
        if not r.request.url.startswith(URL+'/'):
            errors.append(r.request.url)
            return r.abort()
        path=r.request.url[len(URL)+1:].split('?')[0]
        if path=='snapshot':
            return r.fulfill(json=state)
        if not path.startswith('wallpaper/'):
            file=root/path
            return r.fulfill(path=file) if file.is_file() else r.fulfill(status=404,body='')
        key=path.split('/')[-1]
        requests.append(key)
        if not online:
            return r.fulfill(status=503,body='')
        if key.startswith('list-'):
            base='http://cdn-hsyq-static.shanhutech.cn/bizhi/staticwp/202612/'
            return r.fulfill(json={'data':[{'class_id':key[5:],'url':base+f'{len(requests)*100+i:032x}--1.jpg'} for i in range(12)]})
        if key.endswith('--1.jpg'):
            return r.fulfill(path=sample)
        if key.startswith(('hot-','rank-')):
            ids=[i for i,c in cards.items() if key.startswith('hot-') or key.split('-')[1]==c.get('category','fengjing')]
            return r.fulfill(body=''.join(f'<a href="https://www.bizhihui.com/p/{i}.html"></a>' for i in ids))
        if key.startswith('detail-'):
            item=cards[key[7:]]
            return r.fulfill(body=f'<img src="https://www.bizhihui.com/zb_users/cache/thumbs/{item["file"]}" alt="{item["label"]}">')
        if key.endswith('-1920-1080-0.jpg'):
            return r.fulfill(path=SAMPLES/key)
        if key.startswith('top-'):
            return r.fulfill(path=SAMPLES/'catalog.json')
        if key in {x.name for x in SAMPLES.glob('*.*')}:
            return r.fulfill(path=SAMPLES/key)
        errors.append(key)
        return r.fulfill(status=404,body='')

    ctx=browser.new_context(viewport=WIDE,is_mobile=True,has_touch=True,timezone_id='Asia/Shanghai')
    ctx.route('**/*',route)
    p=ctx.new_page()
    p.set_default_timeout(6500)
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.clock.install(time=DAY)
    current='document.body.dataset.deskWall'
    ready="!document.querySelector('#ds-refresh').disabled"
    playing="!v.paused && v.readyState>=2 && v.currentTime>0 && v.muted && v.loop"
    def video(condition):
        p.wait_for_function("()=>{const v=document.querySelector('#ds-video');return "+condition+"}")
    def now():
        return p.evaluate(current)
    def changed(old):
        p.wait_for_function('old=>'+ready+' && '+current+'!==old',arg=old)
        return now()
    def refresh():
        old=now()
        p.locator('#ds-refresh').evaluate('b=>b.click()')
        return changed(old)
    def gallery():
        p.locator('#ds-wallkey').tap()
        p.locator('#ds-chooser').wait_for()
    def source(key):
        old=now()
        gallery()
        p.select_option('.ds-source select',key)
        assert changed(old).startswith(key+'-'),now()
    def pause(on):
        p.evaluate("""on=>{window.onAppPause(on);dispatchEvent(new Event(on?'desk-pause':'desk-resume'))}""",on)
    def restart(wall):
        p.reload()
        p.wait_for_function('wall=>'+ready+' && '+current+'===wall',arg=wall)
    p.goto(URL+'/panel/index.html')
    p.wait_for_function(current+".startsWith('cn-')")
    assert requests[0]=='list-26',requests
    first=now()
    pause(True)
    p.clock.fast_forward(65000)
    assert now()==first
    pause(False)
    second=changed(first)
    p.clock.fast_forward(61000)
    assert now()==second
    gallery()
    p.tap('[data-daily]')
    p.tap('[data-close]')
    p.clock.fast_forward(86400000)
    assert now()==second
    print('跨日唤醒更换一次、关闭每日轮换通过',flush=True)
    walls=[first,second]+[refresh() for _ in range(30)]
    assert len(set(walls))==32
    gallery()
    rows=p.locator('.ds-swatches [data-wall]')
    assert rows.count()==30 and not p.locator('[data-wall='+first+']').count()
    rows.last.tap()
    p.locator('#ds-chooser').wait_for(state='hidden')
    assert now()==walls[2]
    restart(walls[2])
    online=False
    assert refresh().startswith('cn-')
    online=True
    source('wh')
    assert 'top-010-1' in requests
    source('bh')
    assert 'rank-dongman-1' in requests
    assert refresh().startswith('bh-')
    def category(key,expected):
        old=now()
        gallery()
        p.select_option('.ds-kind select',key)
        assert changed(old).startswith('bh-')
        assert expected in requests,requests[-6:]
    category('nature','rank-fengjing-1')
    assert cards[now()[3:]].get('category') is None
    restart(now())
    assert p.locator('.ds-kind select').input_value()=='nature'
    category('all','hot-2')
    category('anime','rank-dongman-1')
    assert cards[now()[3:]]['category']=='dongman'
    print('默认二次元、切换分类、预取隔离、重启记忆通过',flush=True)
    print('30 张淘汰、选回、重启、离线和三种在线来源切换通过',flush=True)
    gallery()
    p.select_option('.ds-source select','hao')
    assert not p.locator('.ds-kind select').is_visible()
    pause(True)
    pause(False)
    assert p.locator('.ds-import').is_visible()
    p.set_viewport_size(TALL)
    p.locator('.ds-import input').set_input_files([clip,sample])
    video(playing)
    movie=now()
    assert movie.startswith('hao-')
    request_count=len(requests)
    p.wait_for_timeout(1450)
    video(playing)
    pause(True)
    video('v.paused')
    pause(False)
    video(playing)
    for cls in ['desk-locked','night']:
        p.evaluate('cls=>document.body.classList.add(cls)',cls)
        video('v.paused')
        p.evaluate('cls=>document.body.classList.remove(cls)',cls)
        video(playing)
    gallery()
    video('v.paused')
    assert rows.count()==2
    p.tap('[data-daily]')
    p.tap('[data-close]')
    video(playing)
    p.clock.fast_forward(86400000)
    assert changed(movie).startswith('hao-')
    video("!v.hasAttribute('src')")
    assert refresh()==movie
    restart(movie)
    video(playing)
    gallery()
    assert p.locator('.ds-source select').input_value()=='hao'
    p.tap('[data-manage]')
    p.tap('[data-wall='+movie+']')
    p.tap('[data-wall='+movie+']')
    p.wait_for_function('w=>'+current+'!==w',arg=movie)
    p.wait_for_function("document.querySelectorAll('.ds-swatches [data-wall]').length===1")
    assert rows.count()==1 and len(requests)==request_count
    assert not errors,errors
    print('视频静音循环、暂停恢复、跨日混合轮换、持久化及移除副本通过',flush=True)
    ctx.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as runner:
        browser=runner.chromium.launch(channel='chrome',headless=True)
        verify(browser,Path(tmp))
        browser.close()
