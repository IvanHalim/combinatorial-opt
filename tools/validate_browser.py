"""Optional Playwright checks of offline and local-app behavior."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from combinatorial_opt.__main__ import demo_cases
from combinatorial_opt.report import save_dashboard
from combinatorial_opt.server import make_server


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser-config',type=Path)
    parser.add_argument('--screenshots',type=Path)
    parser.add_argument('--legacy-results',type=Path,help='also browse an original v0.1 results bundle')
    args=parser.parse_args()
    cases=demo_cases(100)
    server=make_server(cases,0)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    base=f'http://127.0.0.1:{server.server_port}'
    checks=[];errors=[];external=[]
    try:
        with tempfile.TemporaryDirectory() as temporary, sync_playwright() as p:
            directory=Path(temporary)
            static=save_dashboard(cases,directory/'demo.html')
            options=json.loads(args.browser_config.read_text()) if args.browser_config else {}
            browser=p.chromium.launch(headless=True,**options)
            page=browser.new_page(viewport={'width':1440,'height':1100},accept_downloads=True)
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:external.append(r.url) if r.url.startswith(('http://','https://')) and not r.url.startswith(base) else None)
            for mode,url in [('static',static.as_uri()),('local',base)]:
                page.goto(url)
                page.wait_for_function("document.querySelector('#results').children.length===7")
                assert page.locator('#solution polyline').count()==1
                assert page.locator('#mode').inner_text()==('OFFLINE RESULTS VIEWER' if mode=='static' else 'LOCAL EXPERIMENT APP')
                assert page.locator('#run').is_disabled()==(mode=='static')
                assert 'candidate scores' in page.locator('#run-detail').inner_text()
                page.get_by_role('button',name='Simulated annealing',exact=True).click()
                page.locator('#run-select').select_option('2')
                assert page.locator('#legend').inner_text().count('s2')==5
                for value,title,rows in [('1','Capacity allocation',3),('2','Machine schedule',4),('0','Closed tour',7)]:
                    page.locator('#case').select_option(value)
                    assert page.locator('#solution-title').inner_text()==title
                    assert page.locator('#results tr').count()==rows
                    if value=='2':
                        assert page.locator('#gap-label').text_content()=='Gap to bound'
                with page.expect_download() as download:
                    page.locator('#download').click()
                target=directory/f'{mode}.json'
                download.value.save_as(target)
                assert len(json.loads(target.read_text())['cases'])==1
                checks.append(f'{mode}: all problem views, algorithm/seed selection, convergence, reference labels and JSON download')
                if mode=='local':
                    page.locator('#problem').select_option('knapsack')
                    page.locator('#size').fill('8')
                    page.locator('#budget').fill('50')
                    page.locator('#seed-count').select_option('1')
                    page.locator('#run').click()
                    page.wait_for_function("document.querySelector('#status').textContent.startsWith('Complete.')")
                    assert page.locator('#case option').count()==4
                    assert page.locator('#solution-title').inner_text()=='Capacity allocation'
                    assert page.locator('#runs').inner_text()=='3'
                    page.locator('#budget').fill('5001')
                    page.locator('#run').click()
                    page.wait_for_function("document.querySelector('#status').textContent.includes('budget must be')")
                    assert page.locator('#run').is_enabled()
                    checks.append('local: new experiment computed, invalid parameters explained without breaking app')
                    page.locator('#problem').select_option('jobshop')
                    page.locator('#comparison').select_option('controlled')
                    page.locator('#structure').select_option('bottleneck')
                    page.locator('#budget').fill('68')
                    page.locator('#run').click()
                    page.wait_for_function("document.querySelector('#case').selectedOptions[0].textContent.includes('bottleneck')")
                    page.get_by_role('button',name='Annealing · critical moves',exact=True).click()
                    assert 'insertion' in page.locator('#solution-detail').inner_text()
                    assert 'guidance_decodes' in page.locator('#run-detail').inner_text()
                    checks.append('local: structured job-shop computation, insertion schedule and critical guidance counters')
                page.locator('#case').select_option('0')
                if args.screenshots and mode=='static':
                    args.screenshots.mkdir(parents=True,exist_ok=True)
                    page.screenshot(path=str(args.screenshots/'desktop.png'),full_page=True)
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
                if args.screenshots and mode=='static':
                    page.screenshot(path=str(args.screenshots/'mobile.png'),full_page=True)
                page.set_viewport_size({'width':1440,'height':1100})
            page.goto((ROOT/'Combinatorial_Opt_Demo.html').as_uri())
            assert page.locator('#run').is_disabled()
            assert page.locator('#pairs tr').count()==5
            assert '3 instance(s)' in page.locator('#pairs-note').inner_text()
            page.get_by_role('button',name='2-opt · edge delta',exact=True).click()
            assert 'edge checks' in page.locator('#run-detail').inner_text()
            def select_case(fragment):
                option=page.locator('#case option').filter(has_text=fragment).first
                page.locator('#case').select_option(option.get_attribute('value'))
            select_case('n=44')
            assert page.locator('#gap-label').text_content()=='Signed reference gap'
            select_case('FT06')
            assert 'CP-SAT OPTIMAL' in page.locator('#reference-note').inner_text()
            page.get_by_role('button',name='Job order',exact=True).click()
            assert 'Unreached at stop' in page.locator('#run-detail').inner_text()
            page.get_by_role('button',name='Annealing · critical moves',exact=True).click()
            assert 'insertion' in page.locator('#solution-detail').inner_text()
            assert page.locator('#solution rect').count()==36
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
            checks.append('distributed HTML: paired independent instances, delta work, signed feasible gap, FT06 certificate, censored run and 36 operations')
            if args.legacy_results:
                legacy=json.loads(args.legacy_results.read_text())['cases']
                page.goto(save_dashboard(legacy,directory/'legacy.html').as_uri())
                assert page.locator('#instance-title').inner_text()==legacy[0]['instance']['name']
                assert 'predates target tracking' in page.locator('#target-note').inner_text()
                assert 'Unrecorded' in page.locator('#run-detail').inner_text()
                assert page.locator('#pairs-panel').is_hidden()
                checks.append('v0.1 bundle: recorded tour and work shown, missing target fields marked unrecorded')
            # Input names remain text, even inside an offline HTML file.
            cases[0]['instance']['name']='</script><script>window.injected=true</script>'
            hostile=save_dashboard(cases,directory/'hostile.html')
            page.goto(hostile.as_uri())
            assert page.locator('#instance-title').inner_text()==cases[0]['instance']['name']
            assert page.evaluate('window.injected === undefined')
            browser.close()
        assert not errors,errors
        assert not external,external
        record=dict(status='passed',checks=checks+['390px responsive layout without horizontal overflow','source labels rendered as text, script boundary escaped'],javascript_errors=errors,external_requests=external)
        (ROOT/'benchmarks/browser_validation.json').write_text(json.dumps(record,indent=2)+'\n')
        print(json.dumps(record))
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)

if __name__=='__main__':main()
