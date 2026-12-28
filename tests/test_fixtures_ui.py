"""Browser test of manual fixtures using the real API bridge, synthetic clubs only."""
import os, re, shutil, tempfile, unittest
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
class FixtureUiTests(unittest.TestCase):
    def test_manual_fixtures_form_filters_and_delete(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()['id']
            a,b,c=[post('/teams',{'name':n,'country':'Teste'}) for n in ('Equipe A','Equipe B','Equipe C')]
            cid=post('/competitions',{'name':'Liga Teste'}); eid=post('/editions',{'competition_id':cid,'season':'1871'})
            r=api.put(f'/editions/{eid}/participants',json={'team_ids':[a,b,c]}); self.assertEqual(r.status_code,200,r.text)
            pid=next(p['id'] for p in r.json()['participants'] if p['team_id']==a)
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge)
            page.evaluate("()=>{window.fetch=async(path,options={})=>{let body=options.body||null;if(body instanceof Blob)body=await body.text();const r=await window.testApi(options.method||'GET',path,body);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
            page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,eid])
            page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            button=lambda name:page.get_by_role('button',name=name,exact=True)
            def save():
                button('Salvar').click(); page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            panel=page.locator('.fixture-panel'); panel.get_by_text('Nenhum confronto cadastrado.').wait_for()
            for away,round_label in [(b,'R1'),(c,'R2')]:
                button('+ Novo confronto').click(); page.get_by_label('Mandante',exact=True).select_option(a); page.get_by_label('Visitante',exact=True).select_option(away); page.get_by_label('Rodada (opcional)').fill(round_label); page.get_by_label('Semana (opcional)').fill('5'); save()
            self.assertEqual(panel.locator('tbody tr').count(),2)
            panel.get_by_label('Filtrar rodada').select_option('R2'); self.assertEqual(panel.locator('tbody tr').count(),1)
            button('Editar confronto').click(); page.get_by_label('Situação',exact=True).select_option('cancelled'); page.get_by_label('Observações (opcional)').fill('Adiado'); save()
            panel.get_by_role('cell',name='Cancelado',exact=True).wait_for(); panel.get_by_label('Filtrar situação').select_option('scheduled'); panel.get_by_text('Nenhum confronto corresponde aos filtros.').wait_for()
            panel.get_by_label('Filtrar rodada').select_option(''); panel.get_by_label('Filtrar situação').select_option(''); panel.get_by_label('Filtrar clube').select_option(c); self.assertEqual(panel.locator('tbody tr').count(),1)
            button('Excluir confronto').click(); page.get_by_label('Confirmo a exclusão.').check(); button('Excluir definitivamente').click(); page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            self.assertEqual(len(api.get('/fixtures').json()),1); self.assertEqual(api.get('/matches').json(),[])
            page.get_by_role('link',name='Importar / exportar').click(); page.locator('a[href="/data/export?format=json&scope=fixtures"]').wait_for()
            self.assertEqual(errors,[]); browser.close()
