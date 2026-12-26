"""Commit 09: configuração e resultado do sorteio na UI, usando API real."""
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
class KickoffUiTests(unittest.TestCase):
    def test_random_kickoff_form_and_report(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def call(method,path,data=None):
                r=api.request(method,path,json=data); self.assertIn(r.status_code,(200,201),r.text); return r.json()
            for name in ('Clarendon FC','Stoneford AC'):
                t=call('POST','/teams',{'name':name,'country':'Englaland'})
                ids=[call('POST','/players',{'name':f'{name} {i}','team_id':t['id'],'position':'GOL' if i==0 else 'DEF','defense':75,'ctrl':80,'atk':80,'condition':{'energy':0,'injury':0,'risk':0}})['id'] for i in range(8)]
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
                first=page.locator('[name=first_possession]');second=page.locator('[name=second_half_possession]')
                first.wait_for();self.assertEqual(first.input_value(),'home');self.assertEqual(second.input_value(),'away')
                first.select_option('random');self.assertEqual(second.input_value(),'opposite')
                second.select_option('away');self.assertEqual(second.input_value(),'away')
                second.select_option('opposite')
                if os.environ.get('TIKI_UI_KICKOFF_SCREENSHOT'):page.screenshot(path=os.environ['TIKI_UI_KICKOFF_SCREENSHOT'])
                with patch.object(game.RNG,'choice',return_value='away') as rng:
                    page.get_by_role('button',name='Criar e preparar equipes').click()
                    page.get_by_text('Posse inicial: Sorteio ao iniciar',exact=False).wait_for();rng.assert_not_called()
                    page.get_by_role('button',name='Iniciar partida').click()
                    page.locator('.event.kickoff').wait_for()
                    m=call('GET','/matches')[0];m=call('GET','/matches/'+m['id']);name=m['team_names']['away']
                    self.assertIn('Sorteio da posse inicial: '+name,page.locator('.event.kickoff').inner_text());self.assertEqual(m['possession'],'away');self.assertEqual(m['second_half_possession'],'home');rng.assert_called_once_with(game.SIDES)
                    page.locator('#refresh').click();page.locator('.event.kickoff').wait_for();self.assertIn(name,page.locator('.event.kickoff').inner_text());rng.assert_called_once_with(game.SIDES)
                self.assertFalse(errors,errors);page.close();browser.close()
