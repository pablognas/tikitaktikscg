"""Browser coverage of title editor and explicit closure with real API."""
import os,re,shutil,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None
ROOT=Path(__file__).resolve().parents[1]
CHROMIUM=os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')

@unittest.skipUnless(sync_playwright and CHROMIUM,'Playwright e Chromium opcionais.')
class HonoursUiTests(unittest.TestCase):
    def test_manual_title_and_closure(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()
            a,b=[post('/teams',{'name':n,'country':'Teste'})['id'] for n in ('Equipe A','Equipe B')]
            cid=post('/competitions',{'name':'Liga teste'})['id']; eid=post('/editions',{'competition_id':cid,'season':'1872'})['id']
            self.assertEqual(api.put(f'/editions/{eid}/participants',json={'team_ids':[a,b]}).status_code,200)
            post('/results',{'edition_id':eid,'home_team_id':a,'away_team_id':b,'official_score':{'home':2,'away':1}})
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.set_default_timeout(6000); page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge); page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
            page.evaluate('()=>location.hash="competitions"'); page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            def saved():
                page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            page.get_by_role('button',name='+ Novo título histórico').click(); page.get_by_label('Clube campeão').select_option(a); page.get_by_label('Nome histórico da competição').fill('Cupp'); page.get_by_label('Temporada',exact=True).fill('1870'); page.get_by_role('button',name='Salvar',exact=True).click(); saved()
            panel=page.get_by_role('region',name='Títulos históricos'); self.assertIn('Cupp',panel.inner_text()); self.assertEqual(len(api.get('/honours').json()),1)
            page.get_by_role('button',name='Corrigir título',exact=True).click(); page.get_by_label('Clube campeão').select_option(b); page.get_by_label('Confirmo a correção do título.').check(); page.get_by_role('button',name='Salvar',exact=True).click(); saved(); self.assertEqual(api.get('/honours').json()[0]['team_id'],b)
            page.get_by_role('button',name='Abrir edições').click(); page.get_by_role('link',name='Abrir edição',exact=True).click(); page.get_by_role('button',name='Encerrar edição',exact=True).click(); self.assertEqual(page.get_by_label('Campeão',exact=True).input_value(),a)
            page.get_by_label('Confirmo o campeão e o encerramento da edição.').check(); page.get_by_role('button',name='Homologar campeão').click(); saved()
            closure=page.get_by_role('region',name='Encerramento da edição'); self.assertIn('Campeão homologado: Equipe A',closure.inner_text()); self.assertEqual(page.get_by_role('button',name='Editar edição',exact=True).count(),0)
            page.get_by_role('button',name='Reabrir edição',exact=True).click(); page.get_by_label('Confirmo a reabertura e a retirada do título.').check(); page.locator('#modal').get_by_role('button',name='Reabrir edição',exact=True).click(); saved()
            self.assertIn('Homologação anterior retirada',closure.inner_text()); self.assertEqual(page.get_by_role('button',name='Editar edição',exact=True).count(),1)
            page.get_by_role('link',name='Importar / exportar').click(); page.locator('a[href="/data/export?format=json&scope=honours"]').wait_for(); self.assertEqual(errors,[]); browser.close()
