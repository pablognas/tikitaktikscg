"""Dev.10: competition list and isolated edition detail, with real API bridge."""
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
class EditionNavigationTests(unittest.TestCase):
    def test_isolated_editions_and_direct_links(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()['id']
            a,b=[post('/teams',{'name':n,'country':'Teste'}) for n in ('A','B')]
            cid=post('/competitions',{'name':'Liga teste'}); other=post('/competitions',{'name':'Copa teste'})
            ids={year:post('/editions',{'competition_id':cid,'season':year}) for year in ('1870','1872','1871')}
            outsider=post('/editions',{'competition_id':other,'season':'1873'})
            for y in ('1870','1872'):
                self.assertEqual(api.put(f'/editions/{ids[y]}/participants',json={'team_ids':[a,b]}).status_code,200)
            post('/results',{'edition_id':ids['1870'],'home_team_id':a,'away_team_id':b,'official_score':{'home':2,'away':0},'week':5})
            self.assertEqual(api.post(f'/editions/{ids["1870"]}/close',json={'team_id':a,'confirm':True}).status_code,200)
            post('/competition_groups',{'edition_id':ids['1872'],'name':'Grupo atual'})
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; calls=[];page.on('pageerror',lambda e:errors.append(str(e)))
            def bridge(method,path,body):
                calls.append((method,path)); r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge)
            page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
            page.evaluate('cid=>location.hash="competitions/"+cid',cid)
            page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()));page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            listing=page.get_by_role('region',name='Lista de edições');listing.wait_for()
            self.assertEqual(listing.locator('tbody tr td:first-child').all_text_contents(),['1872','1871','1870'])
            self.assertIn('Encerrada',listing.locator('tr').filter(has_text='1870').inner_text())
            self.assertFalse(any('/standings' in p for _,p in calls));self.assertEqual(page.locator('.standings-panel').count(),0)
            listing.get_by_role('link',name='1872',exact=True).click();page.get_by_role('heading',name='Liga teste — Temporada 1872').wait_for()
            self.assertEqual(page.locator('.standings-panel').count(),1);self.assertEqual([p for _,p in calls if '/standings' in p],[f'/editions/{ids["1872"]}/standings'])
            page.get_by_role('button',name='Editar edição',exact=True).click();page.get_by_label('Pontos por vitória').fill('2');page.get_by_role('button',name='Salvar',exact=True).click();page.wait_for_selector('#modal',state='hidden');page.get_by_text('Vitória: 2 · Empate: 1 · Derrota: 0').wait_for()
            page.get_by_role('link',name='Voltar às edições').click();listing.wait_for();listing.get_by_role('link',name='1870',exact=True).click();page.get_by_text('Campeão homologado: A').wait_for();self.assertEqual(page.get_by_role('button',name='Editar edição',exact=True).count(),0)
            page.get_by_role('link',name='Voltar às edições').click();listing.wait_for();listing.get_by_role('link',name='1871',exact=True).click();page.get_by_role('button',name='Excluir edição',exact=True).click();page.get_by_label('Confirmo a exclusão.').check();page.get_by_role('button',name='Excluir definitivamente').click();listing.wait_for();self.assertEqual(listing.get_by_role('link',name='1871',exact=True).count(),0)
            page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,outsider]);page.get_by_text('Edição não encontrada nesta competição.').wait_for()
            page.evaluate('a=>location.hash="club/"+a',a);page.get_by_role('heading',name='Competições disputadas').wait_for();link=page.locator(f'a[href="#competitions/{cid}/{ids["1872"]}"]').first;link.click();page.get_by_role('heading',name='Liga teste — Temporada 1872').wait_for()
            self.assertEqual(errors,[]);browser.close()
