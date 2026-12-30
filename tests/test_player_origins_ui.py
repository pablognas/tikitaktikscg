"""Browser test for independent country filters, inclusive OR and existing controls."""
import os,re,shutil,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
try: from playwright.sync_api import sync_playwright
except ImportError: sync_playwright=None
ROOT=Path(__file__).resolve().parents[1]
CHROMIUM=os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser')
@unittest.skipUnless(sync_playwright and CHROMIUM,'Playwright e Chromium opcionais.')
class PlayerOriginUiTests(unittest.TestCase):
    def test_combined_filters(self):
        with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as api,sync_playwright() as pw:
            def post(url,body):
                r=api.post(url,json=body);self.assertEqual(r.status_code,201,r.text);return r.json()
            team=post('/teams',{'name':'Alfa','country':'Brasil'})['id']
            for name,n,c,tid,ovr in [('Ambos','Brasil','Inglaterra',None,200),('Nacional','Brasil','Espanha',None,250),('Carta','França','Inglaterra',None,150),('Nenhum','França','Espanha',None,100),('Nulo',None,None,team,0),('Vinculado','Brasil',None,team,50)]:
                post('/players',dict(name=name,position='DEF',nationality=n,printed_country=c,team_id=tid,defense=50,ctrl=50,atk=50,ovr=ovr))
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(10000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge);page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
            page.evaluate('()=>location.hash="players"');page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()));page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            n=page.get_by_label('País de origem do jogador',exact=True);c=page.get_by_label('País de origem do clube da carta',exact=True);op=page.get_by_label('Combinar origens',exact=True)
            n.wait_for();names=lambda:page.locator('#player-list tbody tr td:first-child').all_text_contents()
            self.assertEqual(len(names()),6);self.assertTrue(op.is_disabled());n.select_option(label='Brasil');self.assertEqual(names(),['Ambos','Nacional','Vinculado']);self.assertTrue(op.is_disabled())
            c.select_option(label='Inglaterra');self.assertEqual(names(),['Ambos']);self.assertTrue(op.is_enabled());op.select_option('or');self.assertEqual(names(),['Ambos','Carta','Nacional','Vinculado'])
            page.get_by_label('Filtrar equipe').select_option('free');page.locator('#players-sort').select_option('ovr');self.assertEqual(names(),['Nacional','Ambos','Carta'])
            page.get_by_label('Buscar jogador').fill('carta');self.assertEqual(names(),['Carta']);page.get_by_label('Buscar jogador').fill('');c.select_option('');self.assertEqual(names(),['Nacional','Ambos']);self.assertTrue(op.is_disabled());n.select_option('');self.assertEqual(len(names()),4)
            page.get_by_label('Filtrar equipe').select_option(team);self.assertEqual(names(),['Vinculado','Nulo']);self.assertEqual(errors,[]);browser.close()
