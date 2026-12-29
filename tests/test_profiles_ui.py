"""Browser playtest of both profiles, filters and historical performance editor."""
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
class ProfilesUiTests(unittest.TestCase):
    def test_club_profile_player_career_and_manual_performance(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()
            a,b,c=[post('/teams',{'name':n,'country':'Teste'})['id'] for n in ('Alfa FC','Beta AC','Gama FC')]
            p=post('/players',{'name':'Atacante histórico','position':'ATA','team_id':b,'atk':3,'ctrl':2,'defense':1})['id']
            g=post('/players',{'name':'Goleiro Alfa','position':'GOL','team_id':a,'atk':1,'ctrl':2,'defense':3})['id']
            q=post('/players',{'name':'Reserva Alfa','position':'DEF','team_id':a,'atk':1,'ctrl':2,'defense':3})['id']
            liga,copa=[post('/competitions',{'name':n})['id'] for n in ('Liga teste','Cupp teste')]
            e,f=[post('/editions',{'competition_id':k,'season':'1872'})['id'] for k in (liga,copa)]
            for eid in (e,f): self.assertEqual(api.put(f'/editions/{eid}/participants',json={'team_ids':[a,b,c]}).status_code,200)
            def player(pid,name):return {'player_id':pid,'player_name':name}
            def result(home,away,edition,week):
                return {'edition_id':edition,'home_team_id':home,'away_team_id':away,'week':week,'official_score':{'home':1,'away':1},'events':[{**player(p,'Atacante antigo'),'side':'home','type':'goal'}]}
            r=post('/results',{**result(a,b,e,1),'lineups':{'home':{'starters':[player(p,'Atacante antigo'),player(g,'Goleiro Alfa')],'reserves':[player(q,'Reserva Alfa')]}}})
            post('/results',result(b,c,e,2)); post('/results',result(b,c,f,3)); post('/results',{'edition_id':f,'home_team_id':a,'away_team_id':c,'week':4,'official_score':{'home':0,'away':3}})
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[];page.set_default_timeout(10000);page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge);page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
            page.evaluate('()=>location.hash="teams"');page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()));page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            def idle():page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            def saved():page.wait_for_selector('#modal',state='hidden');idle()
            def metric(region,label):return region.locator('.profile-stat').filter(has=page.get_by_text(label,exact=True)).locator('strong').inner_text()
            page.get_by_role('link',name='Alfa FC',exact=True).click();page.get_by_role('button',name='Editar perfil do clube').wait_for();idle()
            stats=page.get_by_role('region',name='Estatísticas coletivas');self.assertEqual(metric(stats,'Jogos'),'2')
            page.get_by_role('button',name='Editar perfil do clube').click();page.get_by_label('Estádio',exact=True).fill('Campo Alfa');page.get_by_label('Caixa (XL)').fill('123,45');page.get_by_label('Cores (#RRGGBB, separadas por vírgula)').fill('#224466');page.locator('#club-color-picker').fill('#ffffff');page.get_by_role('button',name='Adicionar cor selecionada').click();page.get_by_role('button',name='Salvar',exact=True).click();saved()
            profile=api.get(f'/teams/{a}').json();self.assertEqual(profile['cash_cents'],12345);self.assertEqual(profile['colors'],['#224466','#FFFFFF']);self.assertIn('Campo Alfa',page.locator('#content').inner_text());self.assertIn('123,45 XL',page.locator('#content').inner_text())
            page.get_by_label('Competição',exact=True).select_option('id:'+liga);idle();self.assertEqual(metric(stats,'Jogos'),'1')
            history=page.get_by_role('heading',name='Histórico de resultados').locator('..');history.get_by_role('link',name='Detalhes',exact=True).click();page.get_by_role('button',name='Corrigir resultado').click()
            page.get_by_text('Participação efetiva e gols sofridos por goleiro (opcionais)',exact=True).click()
            used=page.locator('[data-perf-side=home][data-perf-role=used]');used.get_by_role('button',name='+ Adicionar entrada',exact=True).click();used.get_by_label('Jogador cadastrado (opcional)').select_option(q)
            keep=page.locator('[data-perf-side=home][data-perf-role=keepers]');keep.get_by_role('button',name='+ Adicionar goleiro',exact=True).click();keep.get_by_label('Jogador cadastrado (opcional)').select_option(g);keep.get_by_label('Gols sofridos',exact=True).fill('1');page.get_by_label('Confirmo a correção do resultado.').check();page.get_by_role('button',name='Salvar',exact=True).click();saved()
            after=api.get('/results/'+r['id']).json();self.assertEqual(after['performance']['home']['used'][0]['player_id'],q);self.assertEqual(after['performance']['home']['keepers'][0]['goals_conceded'],1)
            page.get_by_role('link',name='Alfa FC',exact=True).first.click();page.get_by_label('Ordenar ranking').select_option('goals_conceded');self.assertIn('Goleiro Alfa',page.locator('#profile-rank-table').inner_text());self.assertEqual(metric(stats,'Jogos'),'1')
            page.get_by_label('Ordenar ranking').select_option('goals');page.locator('#profile-rank-table').get_by_role('link',name='Atacante histórico').click();page.get_by_role('region',name='Estatísticas da carreira').wait_for();idle()
            career=page.get_by_role('region',name='Estatísticas da carreira');self.assertEqual(metric(career,'Partidas confirmadas'),'3');self.assertEqual(metric(career,'Gols'),'3')
            page.get_by_label('Clube da carreira').select_option(b);idle();self.assertEqual(metric(career,'Gols'),'2');page.get_by_label('Competição',exact=True).select_option('id:'+liga);idle();self.assertEqual(metric(career,'Gols'),'1');self.assertEqual(page.get_by_label('Clube da carreira').input_value(),b)
            page.get_by_label('Clube da carreira').select_option(a);idle();self.assertEqual(metric(career,'Gols'),'1');page.get_by_label('Competição',exact=True).select_option('id:'+copa);idle();self.assertEqual(metric(career,'Gols'),'0')
            page.get_by_role('button',name='Ocultar menu').click();self.assertIn('sidebar-collapsed',page.locator('body').get_attribute('class') or '')
            self.assertEqual(errors,[]);browser.close()
