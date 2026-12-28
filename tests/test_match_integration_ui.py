"""Browser: play fixture, resume draft, finish in real API, link older result."""
import os, re, shutil, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
from unittest.mock import patch
from tiki import match_engine as game
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None
ROOT=Path(__file__).resolve().parents[1]
CHROMIUM=os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')

@unittest.skipUnless(sync_playwright and CHROMIUM,'Playwright e Chromium opcionais.')
class IntegrationUiTests(unittest.TestCase):
    def test_play_resume_and_link_finished_fixture(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def req(method,path,body=None,status=200):
                r=api.request(method,path,**({'json':body} if body is not None else {})); self.assertEqual(r.status_code,status,r.text); return r.json()
            def post(path,body): return req('POST',path,body,201)['id']
            a,b=[post('/teams',{'name':n,'country':'Teste'}) for n in ('Equipe A','Equipe B')]
            ids={}
            for tid in (a,b):
                ids[tid]=[post('/players',{'name':f'Atleta {i} '+('A' if tid==a else 'B'),'position':'GOL' if i==0 else 'ATA','team_id':tid,'atk':90,'ctrl':70,'defense':50,'condition':{'energy':0,'injury':0,'risk':0}}) for i in range(8)]
                req('PUT',f'/teams/{tid}/default-lineup',{'goalkeeper':ids[tid][0],'outfield':ids[tid][1:7],'reserves':[ids[tid][7]]})
            ref=post('/referees',{'name':'Árbitro','red':1,'yellow':3,'foul':5})
            cid=post('/competitions',{'name':'Liga Teste'}); eid=post('/editions',{'competition_id':cid,'season':'1872'})
            req('PUT',f'/editions/{eid}/participants',{'team_ids':[a,b]})
            fids=[post('/fixtures',{'edition_id':eid,'home_team_id':a,'away_team_id':b,'week':i}) for i in (5,8)]
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge)
            page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
            page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,eid])
            page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            panel=page.locator('.fixture-panel'); panel.get_by_role('link',name='Jogar',exact=True).first.click()
            page.locator('#new-form').wait_for(); self.assertEqual(page.locator('#new-form [name=home]').input_value(),a); self.assertEqual(page.locator('#new-form [name=away]').input_value(),b)
            page.get_by_role('button',name='Criar e preparar equipes').click(); page.get_by_role('button',name='Iniciar partida',exact=True).wait_for()
            m=req('GET','/matches')[0]; self.assertEqual(m['fixture_id'],fids[0]); self.assertEqual(req('GET','/results'),[])
            page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,eid]); panel.get_by_role('link',name='Preparar',exact=True).wait_for(); panel.get_by_role('link',name='Preparar',exact=True).click(); page.get_by_role('button',name='Iniciar partida',exact=True).wait_for()
            # Finish via real engine commands, using existing automatic WO only as test scenario.
            def finish_wo(m):
                mid=m['id']; m=req('POST',f'/matches/{mid}/start',{'version':m['version']})
                def cmd(side,action,data):
                    nonlocal m
                    m=req('POST',f'/matches/{mid}/commands',{'version':m['version'],'side':side,'action':action,'data':data})
                cmd('away','choose_player',{'player':ids[b][0]}); cmd('home','choose_player',{'player':ids[a][0]}); cmd('away','choose_action',{'action':'DEF'}); cmd('home','choose_action',{'action':'ATK'})
                with patch.object(game.RNG,'randint',side_effect=[1,12]): cmd('away','rough',{'use':True})
                self.assertEqual(m['status'],'finished'); return m
            m=finish_wo(m)
            page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,eid]); panel.get_by_role('cell',name='Concluído 3 × 0').wait_for(); panel.get_by_role('link',name='Abrir súmula').wait_for()
            av=req('POST','/matches',{'home':a,'away':b,'minutes':[0,9,18,27,36,45,54,63,72,81],'referee_id':ref,'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5},201); av=finish_wo(av)
            # Reload via route change to see newly finished avulsa.
            page.evaluate('()=>location.hash="matches"'); page.get_by_text('Resultados oficiais (2)').wait_for(); page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,eid])
            panel.get_by_role('button',name='Vincular partida encerrada',exact=True).click(); page.locator('#modal-form [name=match_id]').select_option(av['id']); page.get_by_role('button',name='Salvar',exact=True).click(); page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            self.assertEqual(len(req('GET','/results')),2); self.assertEqual({r['fixture_id'] for r in req('GET','/results')},set(fids)); self.assertEqual(errors,[]); browser.close()
