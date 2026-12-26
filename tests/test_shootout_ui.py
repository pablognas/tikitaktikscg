"""Commit 12: configuração, mapas, cobrança e placar separado na UI."""
import os, re, shutil, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import match_engine as game
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright=None
CHROMIUM=os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')
ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(sync_playwright and CHROMIUM,'Teste opcional: Playwright e Chromium.')
class ShootoutUiTests(unittest.TestCase):
    def test_shootout_form_and_scoreboard(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def call(method,path,data=None):
                r=api.request(method,path,json=data); self.assertIn(r.status_code,(200,201),r.text); return r.json()
            for name in ('Clarendon FC','Stoneford AC'):
                t=call('POST','/teams',{'name':name,'country':'Englaland'})
                ids=[call('POST','/players',{'name':f'{name} {i}','team_id':t['id'],'position':'GOL' if i==0 else 'DEF','defense':75,'ctrl':80,'atk':80,'penalty_shot':[[1,1]],'penalty_cover':[[1,2]],'condition':{'energy':0,'injury':0,'risk':0}})['id'] for i in range(8)]
                call('PUT',f'/teams/{t["id"]}/default-lineup',{'goalkeeper':ids[0],'outfield':ids[1:7],'reserves':ids[7:]})
            call('POST','/referees',{'name':'William Ling','red':1,'yellow':3,'foul':5})
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]
                page.on('pageerror',lambda exc:errors.append(str(exc)))
                page.on('dialog',lambda d:d.accept())
                def bridge(method,path,body):
                    r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
                page.expose_function('testApi',bridge)
                page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
                page.evaluate('()=>location.hash="new"')
                page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()))
                page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
                enabled=page.locator('[name=shootout_enabled]'); enabled.wait_for(); self.assertEqual(enabled.input_value(),'no'); enabled.select_option('yes')
                page.get_by_role('button',name='Criar e preparar equipes').click()
                page.get_by_text('Disputa de pênaltis: Sim',exact=False).wait_for()
                page.get_by_role('button',name='Iniciar partida').click(); page.locator('.event.kickoff').wait_for()
                m=call('GET','/matches')[0]; mid=m['id']; url='/matches/'+mid
                m=call('GET',url)
                for _ in range(200):
                    if m['phase']=='shootout': break
                    side=m['turn']; m=call('GET',url+'?side='+side); z=m['sides'][side]; phase=m['phase']
                    if phase=='choose_player': action,data='choose_player',{'player':z['hand'][0]}
                    elif phase=='choose_action': action,data='choose_action',{'action':'CTRL'}
                    elif phase=='rough': action,data='rough',{'use':False}
                    elif phase=='shoot': action,data='shoot',{'use':False}
                    elif phase=='renew': action,data='draw',{}
                    elif phase=='discard': action,data='discard',{'discard':z['hand'][-1]}
                    elif phase.startswith('reorganize'): action,data='reorganize',{'hand':z['hand']}
                    else: self.fail(phase)
                    m=call('POST',url+'/commands',{'version':m['version'],'side':side,'action':action,'data':data})
                self.assertEqual((m['round'],m['phase']),(10,'shootout'))
                page.locator('#refresh').click(); page.locator('.event.shootout_start').wait_for()
                self.assertIn('DISPUTA DE PÊNALTIS',page.locator('.scoreboard').inner_text())
                page.get_by_role('button',name='Mostrar mão e jogar').click()
                page.locator('.penalty-hand .athlete').first.wait_for()
                self.assertEqual(page.locator('.penalty-reference .map-cell').count(),24)
                self.assertEqual(page.locator('.penalty-hand .athlete').count(),4)
                self.assertEqual(page.locator('.penalty-hand .map-cells').count(),4)
                page.get_by_role('button',name='Próximas').click()
                self.assertEqual(page.locator('.penalty-hand .athlete').count(),3)
                page.get_by_role('button',name='Anterior').click()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollHeight'),770)
                if os.environ.get('TIKI_UI_SHOOTOUT_SCREENSHOT'):page.screenshot(path=os.environ['TIKI_UI_SHOOTOUT_SCREENSHOT'])
                page.locator('.penalty-hand .athlete').first.click()
                page.get_by_role('button',name='Cobrar na disputa').click();page.locator('.event.shootout_kick').wait_for()
                self.assertIn('0 : 0',page.locator('.scoreboard .score').inner_text())
                m=call('GET',url); self.assertEqual(sum(m['shootout']['score'].values()),1);self.assertEqual(len(m['shootout']['kicks']),1)
                self.assertFalse(errors,errors);page.close();browser.close()
