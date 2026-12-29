"""Browser regression for Commit 01 with synthetic clubs and real API bridge."""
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
class CompetitionUiTests(unittest.TestCase):
    def test_create_edit_participants_and_data_page(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            for name in ('Equipe A','Equipe B'): self.assertEqual(api.post('/teams',json={'name':name,'country':'Teste'}).status_code,201)
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge)
            page.evaluate("()=>{window.fetch=async(path,options={})=>{let body=options.body||null;if(body instanceof Blob)body=await body.text();const r=await window.testApi(options.method||'GET',path,body);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
            page.evaluate('()=>location.hash="competitions"')
            page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            button=lambda name:page.get_by_role('button',name=name,exact=True)
            def save():
                button('Salvar').click(); page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            button('+ Nova competição').click(); page.get_by_label('Nome',exact=True).fill('Liga Teste'); save()
            button('Abrir edições').click(); button('+ Nova edição').click(); page.get_by_label('Temporada / edição').fill('1871'); save(); page.get_by_role('link',name='1871',exact=True).click()
            button('Selecionar participantes').click(); page.get_by_label('Equipe A · Teste').check(); page.get_by_label('Equipe B · Teste').check(); save()
            page.get_by_text('Participantes (2)',exact=True).wait_for(); button('Editar edição').click(); page.get_by_label('Pontos por vitória').fill('2'); save()
            page.get_by_text('Vitória: 2 · Empate: 1 · Derrota: 0').wait_for(); page.get_by_text('Participantes (2)',exact=True).wait_for()
            page.get_by_role('link',name='Voltar às edições').click(); button('+ Nova edição').click(); page.get_by_label('Temporada / edição').fill('1872'); save(); page.get_by_role('link',name='1872',exact=True).click(); page.get_by_text('Participantes (0)',exact=True).wait_for()
            button('Atualizar').click(); page.get_by_text('Participantes (0)',exact=True).wait_for(); page.get_by_role('link',name='Voltar às edições').click(); page.get_by_role('link',name='1871',exact=True).click(); page.get_by_text('Participantes (2)',exact=True).wait_for(); self.assertEqual(api.get('/matches').json(),[])
            page.get_by_role('link',name='Importar / exportar').click(); page.locator('a[href="/data/export?format=json&scope=participations"]').wait_for(); self.assertEqual(page.locator('tr').filter(has_text='Participantes').inner_text().split()[1],'2')
            raw=api.get('/data/export').content
            page.locator('#import-file').set_input_files({'name':'test.json','mimeType':'application/json','buffer':raw}); button('Validar arquivo e revisar').click(); page.locator('#import-result').get_by_text('Participantes',exact=True).wait_for(); button('Importar registros').click(); page.locator('#import-result').get_by_text('Importação concluída.',exact=False).wait_for()
            self.assertEqual(errors,[]); browser.close()
