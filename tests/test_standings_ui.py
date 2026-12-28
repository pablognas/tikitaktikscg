"""Browser test: real API bridge, read-only tables, correction and config refresh."""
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
class StandingsUiTests(unittest.TestCase):
    def test_tables_and_refresh(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()
            a,b,c=[post('/teams',{'name':n,'country':'Teste'})['id'] for n in ('Equipe A','Equipe B','Equipe C')]
            cid=post('/competitions',{'name':'Liga teste'})['id']; eid=post('/editions',{'competition_id':cid,'season':'1872'})['id']
            self.assertEqual(api.put(f'/editions/{eid}/participants',json={'team_ids':[a,b,c]}).status_code,200)
            pa=next(p['id'] for p in api.get(f'/editions/{eid}').json()['participants'] if p['team_id']==a)
            g=post('/competition_groups',{'edition_id':eid,'name':'Grupo 1'})['id']; self.assertEqual(api.put(f'/participations/{pa}/group',json={'group_id':g}).status_code,200)
            rid=post('/results',{'edition_id':eid,'home_team_id':a,'away_team_id':b,'official_score':{'home':2,'away':1},'week':5,'yellow_cards':{'home':1}})['id']
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge); page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
            page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,eid])
            page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            section=page.get_by_role('region',name='Classificação automática'); section.get_by_text('Classificação geral',exact=True).wait_for()
            general=section.locator('table').first
            def row(name): return general.get_by_role('row').filter(has_text=name)
            def pts(name): return row(name).locator('td').nth(2).inner_text()
            self.assertEqual(pts('Equipe A'),'3'); self.assertEqual(pts('Equipe C'),'0'); self.assertIn('≥0',row('Equipe B').inner_text()); self.assertIn('V',row('Equipe A').locator('td').last.inner_text()); self.assertEqual(section.locator('details table').first.get_by_role('row').filter(has_text='Equipe A').locator('td').nth(2).inner_text(),'3')
            page.get_by_role('button',name='Editar edição',exact=True).click(); page.get_by_label('Pontos por vitória').fill('2'); page.get_by_label('Desempate 1',exact=True).select_option(''); page.get_by_role('button',name='Salvar',exact=True).click(); page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')"); self.assertEqual(pts('Equipe A'),'2'); self.assertNotIn('wins',api.get(f'/editions/{eid}').json()['tie_breakers'])
            self.assertEqual(api.patch('/results/'+rid+'?confirm=true',json={'official_score':{'home':1,'away':1}}).status_code,200)
            page.get_by_role('button',name='Atualizar',exact=True).click(); page.wait_for_function("!document.body.hasAttribute('aria-busy')"); self.assertEqual(pts('Equipe A'),'1'); self.assertEqual(pts('Equipe B'),'1')
            self.assertEqual(errors,[]); browser.close()
