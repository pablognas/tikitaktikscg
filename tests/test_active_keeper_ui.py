"""Commit 10: seleção do goleiro no duelo, mapas e cobrança; API real via ponte."""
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
class ActiveKeeperUiTests(unittest.TestCase):
    def test_active_keeper_and_penalty_maps(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def call(method,path,data=None):
                r=api.request(method,path,json=data); self.assertIn(r.status_code,(200,201),r.text); return r.json()
            teams={}; keepers={}
            for side,name in [('home','Clarendon FC'),('away','Stoneford AC')]:
                t=call('POST','/teams',{'name':name,'country':'Englaland'}); teams[side]=t['id']
                ids=[call('POST','/players',{'name':f'{name} {i}','team_id':t['id'],'position':'GOL' if i==0 else 'DEF','defense':75,'ctrl':80,'atk':90 if side=='home' else 60,'condition':{'energy':0,'injury':0,'risk':0},'penalty_shot':[[4,6]],'penalty_cover':[[1,1]]})['id'] for i in range(9)]
                keepers[side]=ids[0]; call('PUT',f'/teams/{t["id"]}/default-lineup',{'goalkeeper':ids[0],'outfield':ids[1:8],'reserves':ids[8:]})
            ref=call('POST','/referees',{'name':'William Ling','red':1,'yellow':3,'foul':5})
            m=call('POST','/matches',{**teams,'referee_id':ref['id'],'minutes':[0,9,18,27,36,45,54,63,72,81],'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5}); path='/matches/'+m['id']; m=call('POST',path+'/start',{'version':m['version']})
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[];page.on('pageerror',lambda exc:errors.append(str(exc)))
                def bridge(method,path,body):
                    r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
                page.expose_function('testApi',bridge)
                page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
                page.evaluate('h=>location.hash=h','match/'+m['id']);page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text()));page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
                def reveal():
                    page.get_by_role('button',name='Mostrar mão e jogar').click();page.locator('.private-panel').wait_for()
                def commit(label):
                    page.get_by_role('button',name=label,exact=True).click();page.get_by_role('button',name='Mostrar mão e jogar').wait_for()
                def keeper(side): return page.locator(f'button.athlete[data-player="{keepers[side]}"]')
                def fits(): self.assertLessEqual(page.evaluate('document.documentElement.scrollHeight'),769)
                reveal();self.assertEqual(page.locator('button.athlete').count(),4);self.assertIn('fora da mão',keeper('away').inner_text());keeper('away').click();fits();commit('Revelar jogador ativo');reveal();keeper('home').click();commit('Revelar jogador ativo')
                reveal();self.assertEqual(page.locator('.selection button').all_text_contents(),['Defesa','Controle']);self.assertIn('Sem posse',page.locator('.phase-help').inner_text());page.get_by_role('button',name='Defesa',exact=True).click();commit('Confirmar ação');reveal();self.assertEqual(page.locator('.selection button').all_text_contents(),['Ataque','Controle']);self.assertIn('Ataque (80) ou Controle (70)',page.locator('.phase-help').inner_text());self.assertIn('Com posse',page.locator('.phase-help').inner_text());page.get_by_role('button',name='Ataque',exact=True).click();commit('Confirmar ação')
                self.assertEqual(call('GET',path)['pending']['results'],{'home':80,'away':65});reveal()
                with patch.object(game.RNG,'randint',side_effect=[2,12]): commit('Tentar jogo brusco')
                reveal();commit('Manter mão');reveal();self.assertEqual(keeper('home').count(),0);self.assertIn('fora da mão',page.locator('.penalty-hand .athlete').last.inner_text());self.assertEqual(page.locator('.penalty-hand .athlete').last.locator('.map-cell.marked').count(),1);commit('Manter mão')
                reveal();self.assertEqual(page.locator('.penalty-hand button.athlete').count(),4);self.assertEqual(keeper('home').locator('.map-cell.marked').count(),1);keeper('home').click();fits()
                if os.environ.get('TIKI_UI_KEEPER_SCREENSHOT'):page.screenshot(path=os.environ['TIKI_UI_KEEPER_SCREENSHOT'])
                commit('Cobrar pênalti');m=call('GET',path);self.assertEqual(m['score']['home'],1);self.assertEqual(next(e for e in m['events'] if e['type']=='penalty')['player'],keepers['home']);self.assertEqual(m['sides']['home']['hand_count'],3);self.assertFalse(errors,errors);page.close();browser.close()
