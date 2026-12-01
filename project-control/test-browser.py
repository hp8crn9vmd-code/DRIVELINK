from playwright.sync_api import sync_playwright
from pathlib import Path
import json, hashlib
source=Path(__file__).with_name('index.html').read_bytes()
assert hashlib.sha256(source).hexdigest()=='4884171836c8dc6306d7ba44e2343efcf6f9547b7c9914cd102bead728ea0452'
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page(accept_downloads=True)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('https://drivelink.test/',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=source))
    page.goto('https://drivelink.test/')
    assert page.locator('.metric').first.inner_text()=='0%'
    for name in ['phases','tests','bugs','settings','requirements','report','dashboard']:
        page.locator(f'[data-page={name}]').click()
        assert page.locator('#content').inner_text().strip()
    page.locator('[data-page=tests]').click()
    form=page.locator('#testForm')
    for name,value in [('device','Synthetic CI device'),('method','Synthetic UI test'),('evidence','Synthetic CI fixture only')]:
        form.locator(f'[name={name}]').fill(value)
    form.locator('button[type=submit],button:not([type])').first.click()
    assert page.evaluate('state.tests.length')==1
    page.reload()
    assert page.evaluate('state.tests.length')==1
    page.locator('[data-page=bugs]').click()
    form=page.locator('#bugForm')
    form.locator('[name=title]').fill('Synthetic bug')
    form.locator('[name=repro]').fill('Synthetic reproduction')
    form.locator('button[type=submit],button:not([type])').first.click()
    assert page.evaluate('state.bugs.length')==1
    page.locator('[data-page=settings]').click()
    form=page.locator('#settingForm')
    form.locator('[name=name]').fill('Synthetic setting')
    form.locator('[name=requested]').fill('Synthetic request')
    form.locator('button[type=submit],button:not([type])').first.click()
    assert page.evaluate('state.settings.length')==1
    with page.expect_download() as info:
        page.locator('#export').click()
    exported=Path(info.value.path()).read_bytes()
    assert len(json.loads(exported)['tests'])==1
    page.on('dialog',lambda d:d.accept())
    page.locator('#reset').click()
    assert page.evaluate('state.tests.length')==0
    page.locator('#importFile').set_input_files({'name':'fixture.json','mimeType':'application/json','buffer':exported})
    page.wait_for_function('state.tests.length===1')
    page.reload()
    assert page.evaluate('state.tests.length')==1
    page.evaluate("""()=>{state.bugs.push({id:'evil" autofocus onfocus="window.injected=1',taskId:'01.01',severity:'critical',status:'open',title:'<img src=x onerror=window.injected=1>',createdAt:new Date().toISOString()});route('bugs')}""")
    assert page.locator('[data-bug]').count()==2
    assert page.locator('[autofocus]').count()==0
    assert page.locator('#content img').count()==0
    assert not errors,errors
    # Simulate a quota failure on the real primary storage write.
    page.reload()
    before=page.evaluate('localStorage.getItem(KEY)')
    count=page.evaluate('state.tests.length')
    page.evaluate("""()=>{window.originalSetItem=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===KEY)throw new DOMException('Synthetic quota failure','QuotaExceededError');return window.originalSetItem.call(this,k,v)}}""")
    page.locator('[data-page=tests]').click()
    form=page.locator('#testForm')
    for name,value in [('device','Quota fixture'),('method','Storage failure test'),('evidence','Synthetic quota fixture')]:
        form.locator(f'[name={name}]').fill(value)
    form.locator('button[type=submit],button:not([type])').first.click()
    assert page.evaluate('state.tests.length')==count
    assert page.evaluate('localStorage.getItem(KEY)')==before
    assert page.evaluate('JSON.parse(pendingDraft).tests.length')==count+1
    with page.expect_download() as draft:
        page.get_by_text('تصدير المسودة غير المحفوظة',exact=True).click()
    assert len(json.loads(Path(draft.value.path()).read_bytes())['tests'])==count+1
    page.evaluate('()=>{Storage.prototype.setItem=window.originalSetItem;delete window.originalSetItem;}')
    page.reload()
    assert page.evaluate('state.tests.length')==count
    assert page.evaluate('localStorage.getItem(KEY)')==before
    print('Storage quota failure: rollback, unchanged persisted data, draft export and reload passed.')
    page.screenshot(path='browser-acceptance.png',full_page=True)
    b.close()
    print('Browser acceptance passed: navigation, forms, persistence, export/import, escaping. Synthetic data only.')
