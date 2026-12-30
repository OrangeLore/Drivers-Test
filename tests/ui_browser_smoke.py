"""Optional real Chromium smoke of generated offline Android assets, synthetic storage only."""
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import importlib.util,threading,tempfile,os
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parent.parent
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
spec=importlib.util.spec_from_file_location('build_android',ROOT/'tools'/'build_android.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
with tempfile.TemporaryDirectory(prefix='roadtrip-ui-smoke-') as d:
    out=Path(d);module.build_assets(out)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=d));thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as pl:
            browser_path=os.environ.get('ROADTRIP_TEST_BROWSER');launch={'headless':True}
            if browser_path:launch['executable_path']=browser_path
            browser=pl.chromium.launch(**launch)
            page=browser.new_page(viewport={'width':360,'height':780},is_mobile=True,has_touch=True,device_scale_factor=2)
            errors=[];external=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:external.append(r.url) if not r.url.startswith(f'http://127.0.0.1:{server.server_port}/') and not r.url.startswith('data:') else None);page.on('dialog',lambda d:d.accept())
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html');expect(page.locator('#homeSub')).to_contain_text('25/30');
            expect(page.locator('#rtConsent[open]')).to_be_visible();page.get_by_role('button',name='Enable achievements & rewards').click()
            page.locator('#startBtn').click();
            if page.locator('#rtConsent[open]').is_visible():page.get_by_role('button',name='Enable achievements & rewards').click();page.locator('#startBtn').click()
            expect(page.locator('#qCounter')).to_contain_text('Question 1 of 30')
            visited=[];images=0
            for n in range(30):
                expect(page.locator('#qCounter')).to_contain_text(f'Question {n+1} of 30')
                opts=page.locator('#optList .opt');expect(opts.first).to_be_enabled()
                q=page.evaluate('''()=>{const text=document.getElementById('qText').textContent, topic=document.getElementById('qTopic').textContent, options=[...document.querySelectorAll('#optList .opt span:last-child')].map(x=>x.textContent).sort(),im=document.querySelector('#qImage img')?.getAttribute('src')||null;const m=window.DATASET_ALBERTA.questions.filter(x=>x.q===text&&x.topic===topic&&JSON.stringify([...x.options].sort())===JSON.stringify(options)&&(x.image||null)===im);return m.map(x=>({id:x.id,answer:x.options[x.answer],image:x.image||null}));}''')
                assert len(q)==1,q;row=q[0];assert row['id'] not in visited;visited.append(row['id']);
                if row['image']:
                    images+=1;assert page.locator('#qImage img').evaluate('(x)=>x.complete&&x.naturalWidth>0')
                texts=opts.locator('span:last-child').all_text_contents();answer=texts.index(row['answer']);target=answer if n<25 else (answer+1)%len(texts);opts.nth(target).click()
                expect(page.locator('#quizProgress')).to_have_attribute('aria-valuenow',str(n+1));page.locator('#nextBtn').click()
            expect(page.locator('#scoreBig')).to_have_text('25/30');expect(page.locator('#verdict')).to_contain_text('Practice pass');assert images==8
            if page.locator('#rtAchievement[open]').is_visible():page.get_by_role('button',name='Dismiss all').click()
            expect(page.locator('#resultMsg')).to_contain_text('Practice roadster')
            state=page.evaluate("JSON.parse(localStorage.getItem('rt_rewards_default')||'{}')")
            assert state['practicePasses']==1 and 'car-roadster' in state['owned'] and 'mock-pass' in state['unlocked']
            page.locator('#reviewList [data-rev="flag"]').first.click();expect(page.locator('#reviewList [data-rev="flag"]').first).to_contain_text('excluded from tests')
            page.locator('#rtOpen').click();expect(page.locator('#screen-garage')).to_contain_text('Practice roadster');expect(page.locator('#screen-garage')).to_contain_text('Topic practice progress')
            page.locator('[data-nav="home"]').first.click();page.locator('#learnerBtn').click();expect(page.locator('#qCounter')).to_contain_text('Question 1 of 30');opts=page.locator('#optList .opt');expect(opts.first).to_be_enabled();opts.first.click();expect(page.locator('#quizFeedback')).to_contain_text('Correct answer:');expect(opts.first).to_be_disabled();expect(page.locator('#quizProgress')).to_have_attribute('aria-valuenow','1');page.locator('#nextBtn').click();page.locator('#prevBtn').click();expect(page.locator('#quizFeedback')).to_contain_text('Correct answer:');expect(page.locator('#optList .opt').first).to_be_disabled();page.locator('#quitBtn').click()
            # Intentional missing-image fixture: no normal score or reward from an unavailable graphic.
            page.route('**/images/**',lambda route:route.abort());page.locator('#startBtn').click()
            for n in range(30):
                if page.locator('#qImage img').count() or page.locator('#qImage .imgfail').count():
                    expect(page.locator('#quizFeedback')).to_contain_text('Picture unavailable');expect(page.locator('#optList .opt').first).to_be_disabled();page.locator('#nextBtn').click();break
                expect(page.locator('#optList .opt').first).to_be_enabled();page.locator('#optList .opt').first.click();page.locator('#nextBtn').click()
            else:raise AssertionError('required picture never sampled')
            assert page.evaluate("JSON.parse(localStorage.getItem('ac7_hist_default_alberta')||'[]').length")==1
            assert not external,external;assert not errors,errors
            print(f'PASS generated Android assets on real Chromium 360x780; 30 unique questions, {images} actual images loaded, exact 25/30 practice pass, roadster milestone + reward/garage progress, flag, locked learner feedback/back, missing-image no saved score, no external requests/page JS errors')
            browser.close()
    finally:server.shutdown();server.server_close();thread.join(timeout=2)
