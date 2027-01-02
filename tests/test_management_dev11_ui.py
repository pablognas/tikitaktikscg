"""Browser coverage: administrative forms, sorting without changing lineup and home-first pitch."""
import os,re,shutil,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
try: from playwright.sync_api import sync_playwright
except ImportError: sync_playwright=None
ROOT=Path(__file__).resolve().parents[1]
CHROMIUM=os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser')
@unittest.skipUnless(sync_playwright and CHROMIUM,'Playwright e Chromium opcionais.')
class ManagementUiTests(unittest.TestCase):
    def test_forms_order_and_pitch(self):
        with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as api,sync_playwright() as pw:
            def post(url,body):
                r=api.post(url,json=body);self.assertEqual(r.status_code,201,r.text);return r.json()
            teams=[post('/teams',{'name':name,'country':'Teste'}) for name in ('Alfa','Beta')]
            ids=[]; lineups=[]
            for team in teams:
                players=[post('/players',{'name':f'{team["name"]}-{i}','team_id':team['id'],'position':('GOL' if i==0 else 'DEF' if i<4 else 'ATA'),'defense':10+i,'ctrl':90-i,'atk':50+i,'ovr':i*10 if i else None,'condition':{'energy':0,'injury':0,'risk':0}})['id'] for i in range(8)]
                ids.append(players);ls={'goalkeeper':players[0],'outfield':players[1:7],'reserves':players[7:]};lineups.append(ls);self.assertEqual(api.put('/teams/'+team['id']+'/default-lineup',json=ls).status_code,200)
            ref=post('/referees',{'name':'Árbitro Teste','red':1,'yellow':3,'foul':5})
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(10000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge);page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
            page.evaluate('()=>location.hash="referees"');page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()));page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            def idle():page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            def save():page.get_by_role('button',name='Salvar',exact=True).click();page.wait_for_selector('#modal',state='hidden');idle()
            page.get_by_role('button',name='Editar',exact=True).click();page.get_by_label('Nacionalidade',exact=True).fill('Englaland');save();self.assertEqual(api.get('/referees/'+ref['id']).json()['nationality'],'Englaland')
            page.get_by_role('link',name='Treinadores',exact=True).click();page.get_by_role('button',name='+ Novo treinador').click();page.get_by_label('Nome',exact=True).fill('Treinador Alfa');page.get_by_label('Nacionalidade',exact=True).fill('Englaland');page.get_by_label('Formação favorita').fill('4-3-3');page.get_by_label('Moral',exact=True).fill('-3');page.get_by_label('Clube atual').select_option(teams[0]['id']);save();self.assertEqual(api.get('/coaches').json()[0]['morale'],-3)
            page.evaluate('(id)=>location.hash="players/"+id',teams[0]['id']);page.locator('#players-sort').wait_for();page.locator('#players-sort').select_option('defense');page.locator('#players-group').uncheck();self.assertEqual(page.locator('#player-list tbody tr td:first-child').all_text_contents(),[f'Alfa-{i}' for i in range(7,-1,-1)])
            page.locator('#players-group').check();self.assertEqual(page.locator('#player-list tbody tr td:first-child').all_text_contents(),['Alfa-0','Alfa-3','Alfa-2','Alfa-1','Alfa-7','Alfa-6','Alfa-5','Alfa-4'])
            page.locator('#player-list tbody tr').filter(has_text='Alfa-3').get_by_role('button',name='Editar',exact=True).click();page.get_by_label('Contrato até').fill('1874');save();self.assertEqual(api.get('/players/'+ids[0][3]).json()['contract_until'],1874)
            page.get_by_role('link',name='Alfa-3',exact=True).click();page.get_by_text('Contrato até: 1874',exact=True).wait_for()
            page.evaluate('(id)=>location.hash="club/"+id',teams[0]['id']);page.locator('#club-roster-sort').wait_for();page.get_by_text('Treinador Alfa',exact=True).wait_for();page.locator('#club-roster-sort').select_option('ovr');page.locator('#club-roster-group').uncheck();self.assertEqual(page.locator('#club-roster-table tbody tr td:first-child').all_text_contents(),[f'Alfa-{i}' for i in range(7,-1,-1)])
            self.assertIn('1874',page.locator('#club-roster-table tbody tr').filter(has_text='Alfa-3').inner_text())
            free=post('/players',{'name':'Atleta livre teste','position':'DEF','defense':1,'ctrl':2,'atk':3})
            page.evaluate('()=>location.hash="players"');page.locator('#player-list tbody tr').filter(has_text='Atleta livre teste').get_by_role('button',name='Transferir',exact=True).click()
            page.get_by_label('Destino').select_option(teams[1]['id']);page.get_by_label('Novo contrato até').fill('1875');page.get_by_label('Motivo').fill('Teste');save()
            self.assertEqual(api.get('/players/'+free['id']).json()['contract_until'],1875)
            page.locator('#player-list tbody tr').filter(has_text='Atleta livre teste').get_by_role('button',name='Transferir',exact=True).click()
            page.get_by_label('Destino').select_option('');page.get_by_label('Motivo').fill('Liberação');save();self.assertIsNone(api.get('/players/'+free['id']).json()['contract_until'])
            page.evaluate('(id)=>location.hash="club/"+id',teams[0]['id']);page.locator('#club-roster-table').wait_for()
            page.get_by_role('button',name='Escalação padrão').click();page.locator('#lineup-sort').select_option('ctrl');page.locator('#lineup-group').check();save();self.assertEqual(api.get('/teams/'+teams[0]['id']).json()['default_lineup'],lineups[0])
            m=post('/matches',{'home':teams[0]['id'],'away':teams[1]['id'],'referee_id':ref['id'],'minutes':[0,9,18,27,36,45,54,63,72,81],'first_possession':'away','second_half_possession':'home','reserve_limit':5,'sub_limit':5});r=api.post('/matches/'+m['id']+'/start',json={'version':m['version']});self.assertEqual(r.status_code,200,r.text)
            page.evaluate('(id)=>location.hash="match/"+id',m['id']);page.locator('.pitch .team-field').first.wait_for();self.assertEqual(page.locator('.pitch .team-field').evaluate_all('(els)=>els.map(e=>e.dataset.side)'),['home','away']);self.assertEqual(page.locator('.pitch .team-field-title strong').all_text_contents(),['Alfa','Beta']);self.assertEqual(api.get('/matches/'+m['id']).json()['possession'],'away');self.assertEqual(errors,[]);browser.close()
