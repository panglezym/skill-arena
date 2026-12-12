"""Exercise the standalone game in a network-disabled browser. Requires Playwright."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs' / 'blind'
OUT.mkdir(exist_ok=True, parents=True)


def fits(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    oversized=page.evaluate('''[...document.querySelectorAll('body *')].filter(
        n=>n.clientWidth && n.scrollWidth>n.clientWidth+2 && !n.matches('textarea,.track')
    ).map(n=>n.tagName+"."+n.className+' '+n.scrollWidth+'/'+n.clientWidth)''')
    assert not oversized,oversized


def check(browser, width, language, dark):
    page=browser.new_page(viewport={'width':width, 'height':844}, color_scheme='dark' if dark else 'light')
    page.context.set_offline(True)
    page.set_default_timeout(3000)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.on('request',lambda req: errors.append(req.url) if req.url.startswith('http') else None)
    page.add_init_script('''let seed=4; Math.random=()=> (seed=(seed*16807)%2147483647)/2147483647;''')
    page.goto((ROOT / 'docs' / 'index.html').as_uri())
    fits(page)
    assert page.locator('.play').get_attribute('href').endswith('/skill-arena/blind.html')
    assert '90.9%' in page.locator('#metrics').inner_text()
    page.goto((ROOT / 'docs' / 'blind.html').as_uri()+'?lang='+language)
    assert not errors,errors
    assert page.locator('#install').get_attribute('href')=='https://github.com/panglezym/show-receipts#readme'
    assert page.locator('html').get_attribute('lang').startswith(language)
    stem=f'{width}-{language}'
    seen=set()
    for i in range(3):
        fits(page)
        claim=page.locator('.claim').inner_text()
        assert claim not in seen
        seen.add(claim)
        assert page.locator('#game a, .skill, .reveal').count()==0
        assert page.locator('.choice:enabled').count()==2
        page.mouse.move(1,1)
        page.screenshot(path=OUT / f'{stem}-question{i}.png',full_page=True)
        right=page.evaluate('deck[index].skill')
        pick='AB'[right if i!=1 else 1-right]
        if i==0:
            page.keyboard.press(pick)
        else:
            page.locator('#choice-'+pick).click()
        assert page.locator('.choice:disabled').count()==2
        assert page.locator('.wrong.choice').count()==int(i==1)
        assert page.locator('.skill').get_attribute('id')=='choice-'+'AB'[right]
        assert page.locator('.reveal a').count()==2
        page.keyboard.press('B')
        assert page.evaluate('results.length')==i+1
        page.locator('#lang').click()
        fits(page)
        assert page.locator('.skill').get_attribute('id')=='choice-'+'AB'[right]
        page.locator('#lang').click()
        fits(page)
        if i==1:
            page.screenshot(path=OUT / f'{stem}-answer.png',full_page=True,animations='disabled')
        page.locator('#next').click()
    fits(page)
    assert page.locator('.ticket h1').inner_text()=='2 / 3'
    assert 'https://panglezym.github.io/skill-arena/blind.html' in page.locator('textarea').input_value()
    page.screenshot(path=OUT / f'{stem}-score.png',full_page=True)
    page.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:async value=>window.copied=value},configurable:true})")
    page.locator('#copy').click()
    assert page.evaluate("window.copied")==page.locator('textarea').input_value()
    page.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true})")
    page.locator('#copy').click()
    assert page.locator('[role=status]').inner_text()
    page.locator('#replay').click()
    assert page.locator('.choice:enabled').count()==2
    assert page.evaluate('results.length')==0
    assert not errors,errors
    page.close()
    print(stem, 'OK')


if __name__=='__main__':
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width in (1280,768,390,320):
            for lang in ('en','zh'):
                check(browser,width,lang,lang=='zh')
        browser.close()
