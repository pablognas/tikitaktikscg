"""Teste de interface opcional: pip install playwright; Chromium instalado.
Usa a API real via TestClient, sem abrir porta HTTP. Dados totalmente fictícios.
"""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import match_engine as game

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
CHROMIUM = os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')

@unittest.skipUnless(sync_playwright and CHROMIUM, 'Teste opcional: instale Playwright e Chromium (ou defina TIKI_CHROMIUM).')
class LineupUiTests(unittest.TestCase):
    def test_attributes_live_preview_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def post(url, data):
                r=api.post(url,json=data); self.assertEqual(r.status_code,201,r.text); return r.json()
            def player(team,name,pos,ovr,condition,stats=(65,75,80)):
                return post('/players',{'name':name,'position':pos,'team_id':team['id'],'defense':stats[0],'ctrl':stats[1],'atk':stats[2],'ovr':ovr,'condition':condition})
            zero={'energy':0,'injury':0,'risk':0}
            known={'energy':2,'injury':1,'risk':0}
            t=post('/teams',{'name':'Clarendon FC','country':'Englaland'}); a=post('/teams',{'name':'Stoneford AC','country':'Englaland'})
            g=player(t,'Pickford','GOL',325,known,(110,108,107))
            impro=player(t,'Adão','GOL',220,known)
            defender=player(t,'Terry','DEF',220,known)
            unknown=player(t,'Cole','DEF',None,None)
            others=[player(t,n,p,220,zero) for n,p in [('Gerrard','MEI'),('Lampard','MEI'),('Hunt','ATA'),('Rooney','ATA')]]
            bench=player(t,'Walcott','ATA',0,known)
            lineup={'goalkeeper':g['id'],'outfield':[x['id'] for x in [others[3],defender,impro,unknown,others[0],others[1]]],'reserves':[bench['id']]}
            self.assertEqual(api.put('/teams/'+t['id']+'/default-lineup',json=lineup).status_code,200)
            r=post('/referees',{'name':'William Ling','red':1,'yellow':3,'foul':5})
            m=post('/matches',{'home':t['id'],'away':a['id'],'referee_id':r['id'],'minutes':[0,9,18,27,36,45,54,63,72,81],'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5})
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1440,'height':1000}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
                def bridge(method,path,body):
                    res=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':res.status_code,'body':res.text}
                page.expose_function('testApi',bridge)
                page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
                page.evaluate('()=>location.hash="teams"')
                html=re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())
                page.set_content(html); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
                page.get_by_role('button',name='Escalação',exact=True).first.wait_for()
                page.locator('tbody tr').filter(has_text='Clarendon FC').get_by_role('button',name='Escalação',exact=True).click()
                page.wait_for_selector('#modal-form tbody tr')
                row=lambda p:page.locator(f'#modal-form tr[data-pid="{p["id"]}"]')
                stats=lambda p:row(p).locator('.lineup-stat strong').all_text_contents()
                adjusted=lambda p:row(p).locator('[data-adjusted]').all_text_contents()
                self.assertEqual(stats(g),['110','108','107','325'])
                self.assertEqual(stats(unknown),['65','75','80','—'])
                self.assertEqual(stats(bench)[-1],'0')
                self.assertEqual(adjusted(g),[])
                self.assertEqual(page.locator('[data-lineup-group=starters] tbody tr td:first-child strong').all_text_contents(),['Adão','Pickford','Cole','Terry','Gerrard','Lampard','Rooney'])
                self.assertEqual(page.locator('[data-lineup-group=reserves] tbody tr td:first-child strong').all_text_contents(),['Walcott'])
                self.assertEqual(page.locator('[data-lineup-group=out] tbody tr td:first-child strong').all_text_contents(),['Hunt'])
                page.get_by_role('button',name='Salvar',exact=True).click(); page.wait_for_selector('#modal',state='hidden')
                self.assertEqual(api.get('/teams/'+t['id']).json()['default_lineup'],lineup)
                page.evaluate('(id)=>location.hash="match/"+id',m['id']); page.get_by_role('button',name='Editar escalação e condições').first.wait_for()
                summary=page.locator('.lineup-summary tr').filter(has_text='Pickford'); self.assertEqual(summary.locator('[data-adjusted]').all_text_contents(),['101','—','—'])
                page.get_by_role('button',name='Editar escalação e condições').first.click(); page.wait_for_selector('#modal-form tbody tr')
                self.assertEqual(adjusted(g),['101','—','—'])
                # Compare a prévia à função oficial do motor, inclusive para improvisação.
                s={'players':{impro['id']:impro,defender['id']:defender}}
                self.assertEqual(adjusted(impro),[str(game.score(s,impro['id'],k)) for k in ('DEF','CTRL','ATK')])
                self.assertEqual(adjusted(unknown),['—','—','—'])
                self.assertEqual(adjusted(bench),['56','66','71'])
                row(defender).locator('[data-role]').select_option('goalkeeper')
                self.assertEqual(adjusted(defender),[str(game.score(s,defender['id'],'DEF','goalkeeper')),'—','—'])
                row(defender).locator('[data-role]').select_option('outfield')
                row(impro).locator('[data-role]').select_option('reserves'); self.assertEqual(adjusted(impro),['56','66','71'])
                row(impro).locator('[data-role]').select_option('outfield'); self.assertEqual(adjusted(impro),['46','56','61'])
                row(defender).get_by_label('Terry energia').fill('40'); self.assertEqual(adjusted(defender),['—','—','—'])
                row(defender).get_by_label('Terry risco').fill('1'); self.assertEqual(adjusted(defender),['-20','-10','-5'])
                row(defender).get_by_label('Terry risco').fill('8'); self.assertEqual(adjusted(defender),['-20','-10','-5'])
                row(defender).get_by_label('Terry risco').fill('9'); self.assertEqual(adjusted(defender),['—','—','—'])
                row(defender).get_by_label('Terry risco').fill('0')
                row(defender).get_by_label('Terry energia').fill('3'); row(defender).get_by_label('Terry lesão').fill('2')
                self.assertEqual(adjusted(defender),['49','59','64'])
                row(defender).get_by_label('Terry lesão').fill(''); self.assertEqual(adjusted(defender),['—','—','—'])
                row(defender).get_by_label('Terry lesão').fill('2')
                page.get_by_role('button',name='Preencher condições desconhecidas com zero').click(); self.assertEqual(adjusted(unknown),['65','75','80'])
                if os.environ.get('TIKI_UI_SCREENSHOT'): page.screenshot(path=os.environ['TIKI_UI_SCREENSHOT'])
                page.get_by_role('button',name='Salvar',exact=True).click(); page.wait_for_selector('#modal',state='hidden')
                prep=api.get('/matches/'+m['id']).json()['preparation']['home']
                self.assertEqual(prep['lineup'],lineup)
                self.assertEqual(prep['conditions'][defender['id']],{'energy':3,'injury':2,'risk':0})
                self.assertEqual(api.get('/players/'+defender['id']).json()['condition'],known)
                page.get_by_role('button',name='Editar escalação e condições').first.wait_for()
                page.locator('.lineup-summary tr').filter(has_text='Terry').locator('[data-adjusted]').first.wait_for()
                self.assertEqual(page.locator('.lineup-summary tr').filter(has_text='Terry').locator('[data-adjusted]').all_text_contents(),['49','59','64'])
                page.wait_for_function("()=>!document.body.hasAttribute('aria-busy')")
                self.assertFalse(errors,errors); browser.close()

    def test_dynamic_groups_dropdown_drag_validation_and_cancel(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def post(url,data):
                r=api.post(url,json=data); self.assertEqual(r.status_code,201,r.text); return r.json()
            t=post('/teams',{'name':'Clarendon FC','country':'Englaland'})
            away=post('/teams',{'name':'Stoneford AC','country':'Englaland'})
            known={'energy':2,'injury':1,'risk':0}
            players={name:post('/players',{'name':name,'position':pos,'team_id':t['id'],'defense':80,'ctrl':75,'atk':70,'ovr':225,'condition':known}) for name,pos in [('Rooney','ATA'),('Gerrard','MEI'),('Pickford','GOL'),('Terry','DEF'),('Adão','GOL'),('Cole','DEF'),('Hunt','ATA'),('Lampard','MEI'),('Walcott','ATA')]}
            ids=lambda names:[players[n]['id'] for n in names]
            lineup={'goalkeeper':players['Pickford']['id'],'outfield':ids(['Rooney','Terry','Cole','Gerrard','Lampard','Hunt']),'reserves':ids(['Adão'])}
            self.assertEqual(api.put('/teams/'+t['id']+'/default-lineup',json=lineup).status_code,200)
            ref=post('/referees',{'name':'William Ling','red':1,'yellow':3,'foul':5})
            m=post('/matches',{'home':t['id'],'away':away['id'],'referee_id':ref['id'],'minutes':[0,9,18,27,36,45,54,63,72,81],'first_possession':'home','second_half_possession':'away','reserve_limit':1,'sub_limit':5})
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1440,'height':1100}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
                def bridge(method,path,body):
                    res=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':res.status_code,'body':res.text}
                page.expose_function('testApi',bridge)
                page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
                page.evaluate('()=>location.hash="teams"')
                html=re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())
                page.set_content(html); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
                page.get_by_role('button',name='Escalação',exact=True).first.wait_for()
                open_default=lambda:page.locator('tbody tr').filter(has_text='Clarendon FC').get_by_role('button',name='Escalação',exact=True).click()
                open_default()
                group=lambda g:page.locator(f'[data-lineup-group="{g}"]')
                row=lambda n:page.locator(f'#modal-form tr[data-pid="{players[n]["id"]}"]')
                role=lambda n:row(n).locator('[data-role]')
                names=lambda g:group(g).locator('tbody tr td:first-child strong').all_text_contents()
                counts=lambda:[group(g).locator('[data-group-count]').inner_text() for g in ('starters','reserves','out')]
                self.assertEqual(counts(),['7','1','1'])
                self.assertEqual(names('starters'),['Pickford','Cole','Terry','Gerrard','Lampard','Hunt','Rooney'])
                role('Adão').select_option('outfield'); self.assertEqual(names('starters')[0:2],['Adão','Pickford'])
                self.assertEqual(counts(),['8','0','1']); self.assertTrue(group('reserves').locator('[data-group-empty]').is_visible())
                # Drag to an empty group and verify the dropdown is synchronized.
                row('Walcott').locator('.lineup-drag').drag_to(group('reserves').locator('header'))
                self.assertEqual(role('Walcott').input_value(),'reserves'); self.assertEqual(counts(),['8','1','0'])
                self.assertTrue(group('out').locator('[data-group-empty]').is_visible())
                # Explicit goalkeeper assignment; temporarily invalid selections remain editable.
                role('Adão').select_option('goalkeeper'); self.assertIn('Escolha exatamente 1 goleiro',page.locator('#line-count').inner_text())
                page.get_by_role('button',name='Salvar',exact=True).click(); self.assertIn('Escolha exatamente um goleiro',page.locator('#modal-error').inner_text())
                self.assertEqual(api.get('/teams/'+t['id']).json()['default_lineup'],lineup)
                role('Pickford').select_option('outfield'); self.assertNotIn('Escolha exatamente 1 goleiro',page.locator('#line-count').inner_text())
                row('Adão').locator('.lineup-drag').drag_to(group('starters').locator('header')); self.assertEqual(role('Adão').input_value(),'goalkeeper')
                page.get_by_role('button',name='Cancelar',exact=True).click()
                self.assertEqual(api.get('/teams/'+t['id']).json()['default_lineup'],lineup)
                open_default(); self.assertEqual(counts(),['7','1','1'])
                role('Adão').select_option('outfield'); role('Terry').select_option('reserves')
                self.assertEqual(counts(),['7','1','1'])
                page.get_by_role('button',name='Salvar',exact=True).click(); page.wait_for_selector('#modal',state='hidden')
                expected={'goalkeeper':lineup['goalkeeper'],'outfield':ids(['Rooney','Cole','Gerrard','Lampard','Hunt','Adão']),'reserves':ids(['Terry'])}
                self.assertEqual(api.get('/teams/'+t['id']).json()['default_lineup'],expected)
                # Draft uses its own snapshot and reserve limit, not later default changes.
                page.evaluate('(id)=>location.hash="match/"+id',m['id']); page.get_by_role('button',name='Editar escalação e condições').first.wait_for()
                page.get_by_role('button',name='Editar escalação e condições').first.click()
                self.assertEqual(counts(),['7','1','1'])
                row('Terry').get_by_label('Terry energia').fill('3'); row('Terry').get_by_label('Terry lesão').fill('2')
                role('Terry').select_option('reserves'); self.assertEqual(counts(),['6','2','1'])
                self.assertIn('Limite de 1 reservas excedido',page.locator('#line-count').inner_text())
                row('Adão').locator('.lineup-drag').drag_to(group('starters').locator('header'))
                self.assertEqual(role('Adão').input_value(),'outfield'); self.assertEqual(row('Adão').locator('[data-adjusted]').all_text_contents(),['61','56','51'])
                self.assertEqual(row('Terry').get_by_label('Terry energia').input_value(),'3'); self.assertEqual(row('Terry').locator('[data-adjusted]').all_text_contents(),['64','59','54'])
                self.assertEqual(counts(),['7','1','1']); self.assertEqual(names('starters')[0:2],['Adão','Pickford'])
                if os.environ.get('TIKI_UI_DYNAMIC_SCREENSHOT'):
                    page.set_viewport_size({'width':1440,'height':1400}); page.screenshot(path=os.environ['TIKI_UI_DYNAMIC_SCREENSHOT'])
                page.get_by_role('button',name='Salvar',exact=True).click(); page.wait_for_selector('#modal',state='hidden')
                prep=api.get('/matches/'+m['id']).json()['preparation']['home']
                self.assertEqual(prep['lineup'],expected); self.assertEqual(prep['conditions'][players['Terry']['id']],{'energy':3,'injury':2,'risk':0})
                self.assertEqual(api.get('/players/'+players['Terry']['id']).json()['condition'],known)
                page.wait_for_function("()=>!document.body.hasAttribute('aria-busy')")
                self.assertFalse(errors,errors); browser.close()

    def test_initial_lineups_in_match_timeline(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def post(url,data):
                r=api.post(url,json=data); self.assertEqual(r.status_code,201,r.text); return r.json()
            teams=[]; ids=[]
            for name in ('Clarendon FC','Stoneford AC'):
                t=post('/teams',{'name':name,'country':'Englaland'}); teams.append(t['id'])
                players=[post('/players',{'name':f'{name} {i}','team_id':t['id'],'position':'GOL' if i==0 else 'DEF','defense':75,'ctrl':80,'atk':80,'condition':{'energy':0,'injury':0,'risk':0}})['id'] for i in range(8)]
                ids.append(players)
                self.assertEqual(api.put(f'/teams/{t["id"]}/default-lineup',json={'goalkeeper':players[0],'outfield':players[1:7],'reserves':players[7:]}).status_code,200)
            ref=post('/referees',{'name':'William Ling','red':1,'yellow':3,'foul':5})
            m=post('/matches',{'home':teams[0],'away':teams[1],'referee_id':ref['id'],'minutes':[0,9,18,27,36,45,54,63,72,81],'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5})
            r=api.post(f'/matches/{m["id"]}/start',json={'version':m['version']}); self.assertEqual(r.status_code,200,r.text); m=r.json()
            r=api.post(f'/matches/{m["id"]}/commands',json={'version':m['version'],'side':'home','action':'substitute','data':{'out':ids[0][0],'in':ids[0][7]}}); self.assertEqual(r.status_code,200,r.text); m=r.json()
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox'])
                page=browser.new_page(viewport={'width':1440,'height':1000}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
                def bridge(method,path,body):
                    res=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':res.status_code,'body':res.text}
                page.expose_function('testApi',bridge)
                page.evaluate("()=>{window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
                page.evaluate('(id)=>location.hash="match/"+id',m['id'])
                html=re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())
                page.set_content(html); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
                section=page.locator('.report-lineups'); section.wait_for(); section.locator('summary').click()
                self.assertEqual(section.locator('h3').all_text_contents(),['Clarendon FC','Stoneford AC'])
                self.assertIn('Clarendon FC 0',section.locator('.report-keeper').first.inner_text())
                self.assertIn('Clarendon FC 7',section.locator('ul[aria-label="Reservas"]').first.inner_text())
                self.assertEqual(page.locator('.team-field').evaluate_all('(rows)=>rows.map(r=>r.dataset.side)'),['home','away'])
                self.assertIn('Clarendon FC 7',page.locator('.keeper-zone').first.inner_text())
                self.assertIn('Stoneford AC 0',page.locator('.keeper-zone').last.inner_text())
                self.assertIn('Substituição',page.locator('.timeline').inner_text())
                if os.environ.get('TIKI_UI_REPORT_SCREENSHOT'):
                    page.screenshot(path=os.environ['TIKI_UI_REPORT_SCREENSHOT'],full_page=True)
                r=api.post(f'/matches/{m["id"]}/cancel',json={'version':m['version'],'reason':'Teste'}); self.assertEqual(r.status_code,200,r.text)
                page.locator('#refresh').click(); page.wait_for_selector('.report-lineups[open]'); self.assertIn('Clarendon FC 0',section.locator('.report-keeper').first.inner_text())
                self.assertFalse(errors,errors); browser.close()
