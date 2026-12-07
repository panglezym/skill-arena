"""Optional local QA. Requires Playwright with Chromium installed."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright
import tempfile
root=Path(__file__).resolve().parents[1]
with sync_playwright() as p,tempfile.TemporaryDirectory() as tmp:
    b=p.chromium.launch()
    for sample in ('archive','fixture'):
        for width in (1320,390,320):
            page=b.new_page(viewport={'width':width,'height':850})
            page.set_default_timeout(3500)
            errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto((root/'runs'/sample/'index.html').as_uri())
            assert not errors,errors
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            if width!=320:
                page.screenshot(path=str(root/'runs'/sample/(str(width)+'.png')), full_page=True)
            if sample=='archive':
                assert '90.9%' in page.locator('#metrics').inner_text()
                assert '72.3%' in page.locator('#metrics').inner_text()
                assert '+18.6 pp' in page.locator('#headline').inner_text()
                assert '28 to 8' in page.locator('#headline').inner_text()
                assert page.locator('.chartrow').first.locator('.miss').count()==28
                assert page.locator('.chartrow').last.locator('.miss').count()==8
                assert page.locator('.case summary').first.inner_text().startswith('Medical orders')
                page.locator('#theme').click()
                if width==1320:
                    page.screenshot(path=str(root/'runs'/sample/'dark.png'),full_page=True)
                page.locator('#theme').click()
                page.get_by_role('button',name='Recall',exact=True).click()
                assert '49 / 50' in page.locator('#metrics').inner_text()
                assert page.locator('.case summary').first.inner_text().startswith('Data query')
                assert page.locator('.case').count()==6
                page.get_by_text('New cases',exact=True).click()
                assert page.locator('.case').count()==3 and '30 / 30' in page.locator('#metrics').inner_text()
                assert 'Approx.' not in page.locator('#cost').inner_text()
                page.get_by_text('Reused',exact=True).click()
                assert '19 / 20' in page.locator('#metrics').inner_text()
            if sample=='fixture':
                page.get_by_role('button',name='Recall',exact=True).click()
                page.get_by_role('button',name='Precision',exact=True).click()
                page.locator('.case summary').filter(has_text='Duplicate payment').click()
            else:page.locator('.case summary').first.click()
            assert page.locator('details[open] .extra').first.is_visible()
            if sample=='archive':assert page.locator('details[open] .extra').first.locator('a').count()==2
            else:assert 'charged twice' in page.locator('details[open] .extra').first.inner_text()
            page.locator('#methods summary').click()
            assert page.locator('#documentation').is_visible()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            for kind in ('csv','json'):
                with page.expect_download() as item:page.locator('#'+kind).click()
                f=Path(tmp)/kind
                item.value.save_as(f)
                if kind=='csv': assert len(f.read_text().splitlines())==(7 if sample=='archive' else 9)
                else:assert json.loads(f.read_text())==json.loads((root/'runs'/sample/'results.json').read_text())
            print(sample,width,'OK')
            page.close()
    b.close()
