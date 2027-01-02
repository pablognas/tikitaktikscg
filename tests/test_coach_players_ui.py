"""Browser smoke test of trainer home, filtering and real lineup selection."""
import os,re,shutil,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
try: from playwright.sync_api import sync_playwright
except ImportError: sync_playwright=None
ROOT=Path(__file__).resolve().parents[1]
CHROMIUM=os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser')
@unittest.skipUnless(sync_playwright and CHROMIUM,'Playwright e Chromium opcionais.')
class CoachPlayerUiTests(unittest.TestCase):
    def test_home_filter_enable_and_lineup(self):
        with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as api,sync_playwright() as pw:
            def post(url,body):
                r=api.post(url,json=body);self.assertEqual(r.status_code,201,r.text);return r.json()
            team=post('/teams',{'name':'Alfa','country':'Brasil'})['id']
            coach=post('/coaches',{'name':'Técnico Alfa','nationality':'Brasil','favorite_formation':'4-4-2','morale':2,'team_id':team})
            post('/coaches',{'name':'Técnico Beta','nationality':'França','favorite_formation':'3-5-2','morale':-2})
            ids=[]
            for i in range(6):ids.append(post('/players',{'name':f'Carta-{i}','position':'GOL' if i==0 else 'DEF','team_id':team,'defense':40,'ctrl':40,'atk':40,'condition':{'energy':0,'injury':0,'risk':0}})['id'])
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(10000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge);page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
            page.evaluate('()=>location.hash="coaches"');page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()));page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            n=page.get_by_label('Nacionalidade do treinador',exact=True);n.wait_for();n.select_option(label='Brasil');self.assertEqual(page.locator('#coach-list tbody tr td:first-child').all_text_contents(),['Técnico Alfa'])
            page.get_by_role('link',name='Técnico Alfa',exact=True).click();page.get_by_role('heading',name='Carreira como jogador').wait_for();page.get_by_role('button',name='Habilitar como jogador',exact=True).click()
            page.locator('#modal-form select[name=position]').select_option('DEF');page.get_by_role('button',name='Salvar',exact=True).click();page.get_by_text('Habilitado · posição DEF',exact=False).wait_for()
            pid='coach:'+coach['id'];p=api.get('/players/'+pid).json();self.assertEqual((p['defense'],p['position'],p['penalty_cover']),(0,'DEF',None))
            page.get_by_role('button',name='Condição física',exact=True).click();page.locator('#modal-form input[name=known]').check();page.get_by_role('button',name='Salvar',exact=True).click();page.get_by_text('Energia 0 / Lesão 0 / Risco 0',exact=False).wait_for()
            page.get_by_role('link',name='Alfa',exact=True).click();page.get_by_role('button',name='Escalação padrão',exact=True).wait_for();page.get_by_role('button',name='Escalação padrão',exact=True).click()
            page.get_by_label('Função de Carta-0',exact=True).select_option('goalkeeper')
            for i in range(1,6):page.get_by_label('Função de Carta-'+str(i),exact=True).select_option('outfield')
            page.get_by_label('Função de Técnico Alfa',exact=True).select_option('outfield');page.get_by_role('button',name='Salvar',exact=True).click();page.locator('#modal').wait_for(state='hidden');page.wait_for_function("()=>document.querySelector('#notice').textContent.includes('Alterações salvas')")
            self.assertIn(pid,api.get('/teams/'+team).json()['default_lineup']['outfield'])
            page.get_by_role('link',name='Técnico Alfa',exact=True).first.click();page.get_by_role('button',name='Desabilitar como jogador').wait_for();page.once('dialog',lambda d:d.accept());page.get_by_role('button',name='Desabilitar como jogador').click();page.get_by_role('button',name='Habilitar como jogador',exact=True).wait_for()
            self.assertEqual(api.get('/players/'+pid).status_code,404);self.assertIsNone(api.get('/teams/'+team).json()['default_lineup']);self.assertEqual(errors,[]);browser.close()
