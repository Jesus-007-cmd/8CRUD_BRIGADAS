"""Run with Python Playwright and locally installed chromium."""
import json, os, pathlib, subprocess, sys, tempfile, time, urllib.request
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as dest:
    with subprocess.Popen([sys.executable,'-m','http.server','8768','--bind','127.0.0.1'],cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as server:
        try:
            url='http://127.0.0.1:8768/'
            for _ in range(30):
                try:
                    urllib.request.urlopen(url,timeout=.2).close()
                    break
                except OSError:
                    time.sleep(.1)
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':390,'height':844})
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(url)
                assert page.locator('#stats').inner_text().startswith('10')
                page.locator('[name=confirm]').check()
                assert page.locator('.badge').inner_text()=='Revisado sin cambios'
                page.locator('[name=name]').fill('Equipo ficticio 2')
                assert page.locator('.badge').inner_text()=='No verificado'
                page.locator('[name=status]').select_option('finding')
                page.locator('[name=notes]').fill('Hallazgo de prueba')
                page.locator('#theme').select_option('noche')
                png=bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082')
                page.locator('.photo').nth(1).locator('input:not([hidden])').set_input_files({'name':'foto.png','mimeType':'image/png','buffer':png})
                page.locator('.photo').nth(1).get_by_text('Foto registrada',exact=False).wait_for()
                page.reload()
                page.locator('.photo').nth(1).get_by_alt_text('Evidencia de este recorrido de Equipo ficticio 2').wait_for()
                assert page.locator('.photo').first.get_by_text('Sin fotografía').count()==1
                assert page.locator('html').get_attribute('data-theme')=='noche'
                page.locator('#review').click()
                assert 'Hallazgo de prueba' in page.locator('#summary').inner_text()
                with page.expect_download() as info:
                    page.locator('#export').click()
                path=pathlib.Path(dest)/'run.json'
                info.value.save_as(path)
                export=json.loads(path.read_text())
                assert export['schema']=='recorridos.v1' and len(export['items'])==10
                assert export['items'][0]['evidence']['current'] and not export['items'][0]['evidence']['reference']
                page.locator('#period').fill('2020-01')
                assert 'No verificado' in page.locator('.badge').inner_text()
                page.get_by_text('Brigadas original').click()
                assert page.url.endswith('/brigadas.html')
                assert not errors, errors
                browser.close()
        finally:
            server.terminate()
print('Passed: monthly workflow, confirmation reset, photo persistence, theme, summary, JSON and legacy entry.')
