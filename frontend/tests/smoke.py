"""Production build smoke test; optional Playwright/Chromium, mock API."""
import json, os, pathlib, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parents[1]/'dist'
url='http://127.0.0.1:8769/'
with subprocess.Popen([sys.executable,'-m','http.server','8769','--bind','127.0.0.1','--directory',str(root)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as server:
 try:
  for _ in range(30):
   try: urllib.request.urlopen(url,timeout=.2).close();break
   except OSError: time.sleep(.1)
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None,args=['--no-sandbox'])
   page=b.new_page(viewport={'width':390,'height':844})
   errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(url)
   assert page.locator('#stats .not-existing').count()==0
   assert page.locator('.stats strong').first.inner_text()=='10'
   assert page.locator('aside nav button').count()==10
   name=page.locator('[name=name]')
   name.fill('Unidad ficticia de Norte')
   page.locator('[name=confirm]').check()
   assert page.locator('.badge').inner_text()=='Revisado sin cambios'
   assert page.locator('input[type=date]').input_value()==''
   image=bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082')
   page.locator('.photo').nth(1).locator('input:not([hidden])').set_input_files({'name':'foto.png','mimeType':'image/png','buffer':image})
   page.locator('.photo').nth(1).get_by_role('img').wait_for()
   page.locator('#site').select_option('demo-sur')
   assert name.input_value()=='Extintor de ejemplo'
   assert page.get_by_text('Sin fotografía',exact=True).count()==2
   page.locator('#site').select_option('demo-norte')
   assert name.input_value()=='Unidad ficticia de Norte'
   page.locator('.photo').nth(1).get_by_role('img').wait_for()
   name.fill('Equipo ficticio editado')
   assert page.locator('.badge').inner_text()=='No verificado'
   page.locator('#theme').select_option('noche')
   page.reload()
   assert page.locator('html').get_attribute('data-theme')=='noche'
   assert page.locator('.photo').first.get_by_text('Sin fotografía').count()==1
   page.get_by_role('button',name='Ver resumen').click()
   assert 'Equipo ficticio editado' in page.locator('#summary').inner_text()
   with page.expect_download() as dl: page.get_by_role('button',name='Descargar JSON').click()
   payload=json.loads(pathlib.Path(dl.value.path()).read_text())
   assert payload['site']=='demo-norte' and payload['schema']=='recorridos.v1'
   assert payload['items'][0]['evidence']['current']
   puts=[]
   def server_api(route):
    assert route.request.headers['authorization']=='Bearer demo-key'
    if route.request.url.endswith('/sites'):
     route.fulfill(json={'sites':[{'id':'a','name':'Prueba A','role':'inspector'},{'id':'b','name':'Prueba B','role':'auditor'}]})
    elif route.request.method=='PUT':
     puts.append(route.request.post_data_json)
     route.fulfill(status=409,json={})
    else: route.fulfill(json={'revision':0,'items':[]})
   page.route('**/api/v1/**',server_api)
   page.locator('#mode').select_option('remote')
   page.locator('[name=accessKey]').fill('demo-key')
   page.get_by_role('button',name='Conectar').click()
   page.get_by_role('button',name='Cargar del servidor').click()
   page.get_by_role('button',name='Agregar punto').click()
   assert not puts and page.locator('.photos').count()==0
   page.get_by_role('button',name='Guardar en servidor').click()
   page.get_by_role('status').get_by_text('Hay una versión más reciente',exact=False).wait_for()
   assert puts[0]['revision']==0 and set(puts[0]['items'][0])=={'id','category','name','location','status','notes','date'}
   assert not page.evaluate("JSON.stringify(localStorage).includes('demo-key')")
   page.on('dialog',lambda dialog:dialog.accept())
   page.locator('#site').select_option('b')
   page.get_by_role('button',name='Cargar del servidor').click()
   page.get_by_text('Periodo vacío',exact=False).wait_for()
   assert page.get_by_role('button',name='Agregar punto').is_disabled()
   assert page.get_by_role('button',name='Guardar en servidor').is_disabled()
   assert not errors, errors
   b.close()
 finally: server.terminate()
print('PASS production / 390px: CAC isolation, evidence, statuses, theme, export, explicit online writes, conflict and auditor.')
