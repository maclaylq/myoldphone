"""检查本地预览的时钟、日期、额度摘要底色与极端排版。只分析模拟界面。"""
import json
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "out"
VIEWS = ((780,360), (360,780), (792,360), (360,792), (640,360), (360,640))


def light(color):
    def channel(x):
        v = x / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.05 + sum(channel(c)*k for c,k in zip(color,(0.2126,0.7152,0.0722)))


def measure(page, width, height):
    rects = page.evaluate("""async () => {
      await document.fonts.ready;
      for (const [sel,value] of [
        ['.ds-app b','99+'],['.ds-summary b','100%'],
        ['.ds-focus .ds-title','版本发布及回归验证 外部测试']
      ]) document.querySelectorAll(sel).forEach(e=>e.textContent=value);
      const blocks = ['.ds-time','.ds-date','.ds-summary','.ds-apps','.ds-feature'];
      return blocks.map(sel=>{
        const el=document.querySelector(sel), box=el.closest('.ds');
        const {left,top,right,bottom}=el.getBoundingClientRect();
        const overflow=Math.max(el.scrollWidth-el.clientWidth, box.scrollHeight-box.clientHeight);
        return [sel,[left,top,right,bottom].map(Math.round),overflow];
      });
    }""")
    for name,(x,y,right,bottom),overflow in rects:
        assert 0 <= x < right <= width and 0 <= y < bottom <= height and overflow<=1, (name,rects)
    # 隐去文字，读取已合成的壁纸和遮罩；用较暗的前景色近似估算最小对比度。
    page.evaluate("document.querySelectorAll('.ds-clock,.ds-focus').forEach(e=>e.style.visibility='hidden')")
    image=Image.open(BytesIO(page.screenshot()))
    page.evaluate("document.querySelectorAll('.ds-clock,.ds-focus').forEach(e=>e.style.visibility='')")
    result={}
    for (name,(x,y,right,bottom),_),rgb in zip(rects,[(255,225,164),(255,242,214),(255,183,108),(255,183,108),(223,223,201)]):
        peak=max(light(image.getpixel((i,j))) for i in range(x,right,2) for j in range(y,bottom,2))
        result[name]=round(light(rgb)/peak,2)
    return result


if __name__ == '__main__':
    with sync_playwright() as runner:
        browser = runner.chromium.launch(channel="chrome",headless=True)
        page = browser.new_page(viewport=dict(width=780,height=360),has_touch=True)
        page.set_default_timeout(4000)
        page.goto((OUT/'preview/panel/index.html').as_uri())
        page.wait_for_selector('.ds-time')
        originals=['eva','mars','torus','garden','hexagon','black']
        samples=[]
        for _ in range(6):
            if samples:
                page.locator('#ds-refresh').tap()
            page.wait_for_function("""previous=>{
              const id=document.body.dataset.deskWall;
              return id.startsWith('cn-') && !previous.includes(id);
            }""",arg=samples)
            samples.append(page.locator('body').get_attribute('data-desk-wall'))
        results, failures = {}, []
        for w,h in VIEWS:
            page.set_viewport_size(dict(width=w,height=h))
            page.wait_for_timeout(700)
            size=f"{w}×{h}"
            results[size]={}
            assert page.evaluate("""()=>{
              const buttons=[...document.querySelectorAll('#ds-wall-tools button')];
              const dots=document.querySelector('#dots').getBoundingClientRect();
              return buttons.length===2 && buttons.every(b=>{
                const {x,y,width,height}=b.getBoundingClientRect();
                return x>dots.right && x+width<innerWidth && y>innerHeight*.9 &&
                  b.innerText.trim()==='' && b.querySelector('svg') &&
                  [y-10,y+height/2].every(t=>document.elementFromPoint(x+width/2,t)?.closest('button')===b);
              }) && getComputedStyle(document.querySelector('.page[data-id=desk]')).backgroundImage==='none';
            }"""),size
            for wall in samples+originals:
                page.locator('#ds-wallkey').tap()
                page.locator('#ds-chooser').wait_for()
                group='history' if wall in samples else 'originals'
                if not page.locator('[data-wall='+wall+']').count():
                    page.locator('[data-list='+group+']').tap()
                page.evaluate("Promise.all([...document.querySelectorAll('.ds-swatches img')].map(i=>i.decode()))")
                if wall=='eva' and {w,h}=={780,360}:
                    page.screenshot(path=OUT/'shots'/('walls-wide.png' if w>h else 'walls-tall.png'))
                if wall==samples[0] and {w,h}=={780,360}:
                    page.screenshot(path=OUT/'shots'/('recent-wide.png' if w>h else 'recent-tall.png'))
                page.locator('[data-wall='+wall+']').tap()
                page.locator('#ds-chooser').wait_for(state='hidden')
                assert page.locator('body').get_attribute('data-desk-wall')==wall
                page.wait_for_timeout(120)
                if {w,h}=={780,360}:
                    page.screenshot(path=OUT/'shots'/(wall+('-wide.png' if w>h else '-tall.png')))
                values=measure(page,w,h)
                results[size][wall]=values
                failures.extend((size,wall,k,v) for k,v in values.items() if v<(3 if k=='.ds-time' else 4.5))
            print(size,'12 种背景、均匀遮罩和图标触摸范围已检查',flush=True)
        (OUT/'contrast.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
        browser.close()
        assert not failures,failures
