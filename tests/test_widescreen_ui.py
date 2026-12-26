"""Commit 08: viewport, paginação e privacidade com API real via TestClient."""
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
class WidescreenUiTests(unittest.TestCase):
    def test_viewports_pagination_and_penalty_maps(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def call(method,path,data=None):
                r=api.request(method,path,json=data); self.assertIn(r.status_code,(200,201),r.text); return r.json()
            teams=[]
            for name in ('Clarendon FC','Stoneford AC'):
                t=call('POST','/teams',{'name':name,'country':'Englaland'}); teams.append(t['id'])
                ids=[call('POST','/players',{'name':f'{name} {i}','team_id':t['id'],'position':'GOL' if i==0 else 'DEF','defense':75,'ctrl':80,'atk':80,'condition':{'energy':0,'injury':0,'risk':0},'penalty_shot':[[1,1],[4,6]],'penalty_cover':[[1,1],[2,2]]})['id'] for i in range(16)]
                call('PUT',f'/teams/{t["id"]}/default-lineup',{'goalkeeper':ids[0],'outfield':ids[1:11],'reserves':ids[11:]})
            ref=call('POST','/referees',{'name':'William Ling','red':1,'yellow':3,'foul':5})
            m=call('POST','/matches',{'home':teams[0],'away':teams[1],'referee_id':ref['id'],'minutes':[0,9,18,27,36,45,54,63,72,81],'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5}); path='/matches/'+m['id']; m=call('POST',path+'/start',{'version':m['version']})
            def cmd(action,data=None):
                nonlocal m
                m=call('POST',path+'/commands',{'version':m['version'],'side':m['turn'],'action':action,'data':data or {}})
            def duel():
                for _ in range(2):
                    v=call('GET',path+'?side='+m['turn']); cmd('choose_player',{'player':v['sides'][m['turn']]['hand'][0]})
                for _ in range(2): cmd('choose_action',{'action':'CTRL'})
                self.assertEqual(m['phase'],'rough')
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
                def bridge(method,path,body):
                    r=api.request(method,path,content=body,headers={'content-type':'application/json'});return {'status':r.status_code,'body':r.text}
                page.expose_function('testApi',bridge)
                page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}")
                page.evaluate('h=>location.hash=h','match/'+m['id']); page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text());page.add_script_tag(content=(ROOT/'web/app.js').read_text())
                def fits():
                    dims=page.evaluate('()=>({w:document.documentElement.scrollWidth,h:document.documentElement.scrollHeight,vw:innerWidth,vh:innerHeight,board:document.querySelector(".match-board").getBoundingClientRect().bottom,report:document.querySelector(".match-report").getBoundingClientRect().bottom})')
                    self.assertLessEqual(dims['w'],dims['vw']+1,dims);self.assertLessEqual(dims['h'],dims['vh']+1,dims);self.assertLessEqual(dims['board'],dims['vh']+1,dims);self.assertLessEqual(dims['report'],dims['vh']+1,dims)
                def reveal(): page.get_by_role('button',name='Mostrar mão e jogar').click();page.locator('.private-panel').wait_for()
                def reload(): page.locator('#refresh').click();page.get_by_role('button',name='Mostrar mão e jogar').wait_for()
                page.get_by_role('button',name='Mostrar mão e jogar').wait_for();fits();reveal();fits()
                self.assertEqual(page.locator('button.athlete').count(),4); self.assertEqual(page.locator('.keeper-zone').count(),2)
                page.locator('button.athlete').first.click(); chosen=page.locator('button.athlete.selected').inner_text();page.get_by_role('button',name='Reservas e goleiro').click();page.get_by_role('button',name='Voltar à mesa').click();self.assertEqual(page.locator('button.athlete.selected').inner_text(),chosen)
                page.locator('#menu-toggle').click();fits();page.set_viewport_size({'width':1920,'height':1080});fits();page.set_viewport_size({'width':1366,'height':768});page.locator('#menu-toggle').click();fits()
                # Two complete duels create two discarded cards on each side.
                for _ in range(2):
                    duel();cmd('rough',{'use':False})
                    for _ in range(2):
                        cmd('draw');v=call('GET',path+'?side='+m['turn']);cmd('discard',{'discard':v['sides'][m['turn']]['hand'][-1]})
                duel()
                with patch.object(game.RNG,'randint',side_effect=[2,12]): cmd('rough',{'use':True})
                self.assertEqual(m['phase'],'reorganize_penalty')
                # Advance defender if necessary, then test attacking hand and discarded pool.
                if m['turn']!='home':
                    v=call('GET',path+'?side='+m['turn']);cmd('reorganize',{'hand':v['sides'][m['turn']]['hand']})
                reload();reveal();page.locator('.penalty-hand').wait_for();fits();self.assertEqual(page.locator('.penalty-reference').count(),1);self.assertEqual(page.locator('.penalty-hand button.athlete').count(),4)
                page.locator('.penalty-hand button.athlete').first.click();page.get_by_role('button',name='Próximas').click();self.assertEqual(page.locator('.penalty-hand button.athlete').count(),1);page.locator('.penalty-hand button.athlete').first.click();page.get_by_role('button',name='Anterior').click();self.assertEqual(page.locator('.penalty-hand button.athlete.selected').count(),1);self.assertIn('2 selecionada(s)',page.locator('.hand-pages').inner_text());fits()
                page.locator('.report-lineups summary').click();fits();self.assertGreater(page.locator('.timeline').evaluate('e=>e.scrollHeight'),page.locator('.timeline').evaluate('e=>e.clientHeight'))
                page.locator('.report-lineups summary').click();page.locator('#menu-toggle').click();fits();page.set_viewport_size({'width':1920,'height':1080});fits();page.set_viewport_size({'width':1366,'height':768});fits()
                if os.environ.get('TIKI_UI_WIDESCREEN_SCREENSHOT'):page.screenshot(path=os.environ['TIKI_UI_WIDESCREEN_SCREENSHOT'])
                page.set_viewport_size({'width':390,'height':844});self.assertTrue(page.get_by_role('button',name='Confirmar (2/3)').is_visible());self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),391)
                self.assertFalse(errors,errors);page.close();browser.close()
