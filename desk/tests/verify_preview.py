"""从磁盘打开最终预览，验证横竖屏控制和示例数据开关。"""
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]/'out'
with sync_playwright() as run:
    browser=run.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page(viewport=dict(width=1120,height=738))
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda req:errors.append(req.url) if req.url.startswith('http') else None)
    page.goto((root/'预览.html').as_uri())
    inner=page.frames[1]
    inner.wait_for_selector('.ds-clock',timeout=5000)
    def check(key):
        page.wait_for_timeout(1050)
        current = inner.evaluate("""()=>document.elementFromPoint(innerWidth/2,innerHeight/2).closest('.page')?.dataset.id""")
        print(key,current,flush=True)
        assert current==key
    def tap(name):
        page.locator('button[data-action='+name+']').click()
    def shoot(name):
        page.screenshot(path=root/'shots'/(name+'.png'))
    check('desk')
    shoot('preview')
    tap('usage')
    check('usage')
    tap('rotate')
    check('usage')
    shoot('preview-tall')
    tap('desk')
    check('desk')
    tap('plan')
    check('plan')
    tap('rotate')
    check('plan')
    tap('desk')
    check('desk')
    tap('notice')
    page.wait_for_timeout(350)
    assert '微信 3' in inner.locator('body').inner_text()
    tap('quiet')
    inner.wait_for_function("document.querySelector('.ds-focus').innerText.includes('206.35M')",timeout=5000)
    tap('offline')
    inner.wait_for_function("document.querySelector('#desk-status').innerText.includes('离线')",timeout=5000)
    tap('offline')
    inner.wait_for_function("document.querySelector('#desk-status').innerText===''",timeout=5000)
    assert not errors,errors
    print('离线预览无外部请求，七个控制项均可用')
    browser.close()
