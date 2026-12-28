"""Browser test of shared URL, links, filters and empty comparison."""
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
class HeadToHeadUiTests(unittest.TestCase):
    def test_shared_page_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text);return r.json()
            a,b,c=[post('/teams',{'name':n,'country':'Teste'})['id'] for n in ('Alfa FC','Beta AC','Gama FC')]
            liga,copa=[post('/competitions',{'name':n})['id'] for n in ('Liga teste','Cupp teste')]
            e,f,g=[post('/editions',{'competition_id':k,'season':s})['id'] for k,s in ((liga,'1871'),(liga,'1872'),(copa,'1872'))]
            for eid in (e,f,g):self.assertEqual(api.put(f'/editions/{eid}/participants',json={'team_ids':[a,b,c]}).status_code,200)
            def result(home,away,edition,week,score,**kw):return post('/results',{'edition_id':edition,'home_team_id':home,'away_team_id':away,'week':week,'official_score':dict(zip(('home','away'),score)),**kw})
            r=result(a,b,f,2,(2,0));result(b,a,e,3,(1,1),shootout_score={'home':4,'away':5});result(b,a,g,4,(3,1));result(a,c,f,5,(9,0))
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1366,'height':768});errors=[];page.set_default_timeout(10000);page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge);page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
            page.evaluate('()=>location.hash="teams"');page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()));page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            def idle():page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            def home(name):page.get_by_role('link',name=name,exact=True).first.click();page.get_by_role('region',name='Retrospectos entre clubes').wait_for()
            def compare(opponent):
                page.get_by_label('Adversário para retrospecto').select_option(opponent);page.get_by_role('button',name='Comparar clubes').click();page.get_by_role('region',name='Comparação histórica').wait_for();idle()
            def count():return page.get_by_role('region',name='Histórico de confrontos').locator('tbody tr').count()
            home('Alfa FC');section=page.get_by_role('region',name='Retrospectos entre clubes');pair=section.get_by_role('row').filter(has_text='Beta AC').get_by_role('link',name='Retrospecto');href=pair.get_attribute('href');pair.click();page.get_by_role('region',name='Comparação histórica').wait_for();self.assertEqual(count(),3);self.assertIn('4 × 5',page.get_by_role('region',name='Histórico de confrontos').inner_text())
            page.get_by_label('Competição',exact=True).select_option('id:'+liga);idle();self.assertEqual(count(),2);page.get_by_label('Temporada',exact=True).select_option('season:1872');idle();self.assertEqual(count(),1);page.get_by_label('Mando',exact=True).select_option(b);idle();self.assertEqual(count(),0);self.assertIn('Nenhuma partida registrada',page.get_by_role('region',name='Comparação histórica').inner_text());page.get_by_label('Mando',exact=True).select_option(a);idle();self.assertEqual(count(),1)
            page.get_by_role('region',name='Histórico de confrontos').get_by_role('link',name='Detalhes').click();page.get_by_role('button',name='Corrigir resultado').wait_for();self.assertIn('Alfa FC',page.locator('#content').inner_text())
            home('Beta AC');compare(a);self.assertEqual(page.evaluate('location.hash'),href);self.assertEqual(count(),1);page.get_by_role('button',name='Limpar filtros').click();idle();self.assertEqual(count(),3)
            home('Beta AC');compare(c);self.assertEqual(count(),0);self.assertIn('Nenhuma partida registrada',page.get_by_role('region',name='Comparação histórica').inner_text())
            # Inverted deep link normalizes to the same pair URL.
            page.evaluate('(h)=>location.hash=h','#h2h/'+ '/'.join(sorted([a,b],reverse=True)));page.wait_for_function('(h)=>location.hash===h',arg=href);page.get_by_role('heading',name='Retrospecto direto').wait_for();page.wait_for_function("document.querySelectorAll('[aria-label=\"Histórico de confrontos\"] tbody tr').length===3")
            self.assertEqual(errors,[]);browser.close()
