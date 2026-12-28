"""Browser test of manual groups using the real API bridge, synthetic clubs only."""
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
class GroupUiTests(unittest.TestCase):
    def test_groups_move_rename_order_and_history(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()['id']
            a,b=[post('/teams',{'name':n,'country':'Teste'}) for n in ('Equipe A','Equipe B')]
            cid=post('/competitions',{'name':'Liga Teste'}); eid=post('/editions',{'competition_id':cid,'season':'1871'})
            r=api.put(f'/editions/{eid}/participants',json={'team_ids':[a,b]}); self.assertEqual(r.status_code,200,r.text)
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
            for name in ('Grupo 1','Grupo 2'):
                button('+ Novo grupo').click(); page.get_by_label('Nome do grupo').fill(name); save()
            section=lambda name:page.locator('.competition-group').filter(has=page.get_by_role('heading',name=re.compile('^'+name)))
            def move(label):
                button('Mover Equipe A').click(); page.get_by_label('Grupo de destino').select_option(label=label); save()
            move('Grupo 1'); self.assertEqual(section('Grupo 1').get_by_text('Equipe A',exact=True).count(),1)
            move('Grupo 2'); self.assertEqual(section('Grupo 1').get_by_text('Equipe A',exact=True).count(),0); self.assertEqual(section('Grupo 2').get_by_text('Equipe A',exact=True).count(),1)
            section('Grupo 2').get_by_role('button',name='Editar grupo').click(); page.get_by_label('Nome do grupo').fill('Final'); page.get_by_label('Ordem visual').fill('0'); save()
            # Group 1 has order 0 too; deterministic order is then by name.
            self.assertIn('Final',page.locator('.competition-group h4').first.inner_text())
            button('Atualizar').click(); page.get_by_text('Histórico de movimentações (2)',exact=True).wait_for(); page.locator('.group-history summary').click(); self.assertEqual(page.locator('.group-history tbody tr').count(),2)
            move('Sem grupo'); self.assertEqual(section('Sem grupo').get_by_text('Equipe A',exact=True).count(),1)
            page.get_by_text('Histórico de movimentações (3)',exact=True).wait_for(); self.assertEqual(len(page.get_by_role('button',name='Mover Equipe A',exact=True).all()),1)
            p=next(p for p in api.get('/participations').json() if p['team_id']==a); self.assertEqual(p['id'],pid); self.assertIsNone(p['group_id']); self.assertEqual(api.get('/matches').json(),[])
            page.get_by_role('link',name='Importar / exportar').click(); page.locator('a[href="/data/export?format=json&scope=competition_groups"]').wait_for(); page.locator('a[href="/data/export?format=json&scope=group_moves"]').wait_for()
            self.assertEqual(errors,[]); browser.close()
