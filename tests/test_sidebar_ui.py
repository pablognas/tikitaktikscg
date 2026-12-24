"""Regressão do menu recolhível no Chromium, com API real via TestClient."""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from tiki.api import create_app

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

CHROMIUM = os.environ.get('TIKI_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')


@unittest.skipUnless(sync_playwright and CHROMIUM, 'Teste opcional: instale Playwright e Chromium.')
class SidebarUiTests(unittest.TestCase):
    def test_sidebar_persistence_layout_and_match_selection(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api:
            def post(url, data):
                r = api.post(url, json=data)
                self.assertEqual(r.status_code, 201, r.text)
                return r.json()
            teams = []
            for name in ('Clarendon FC', 'Stoneford AC'):
                t = post('/teams', {'name': name, 'country': 'Englaland'})
                teams.append(t['id'])
                ids = [post('/players', {'name': f'{name} {i}', 'team_id': t['id'], 'position': 'GOL' if i == 0 else 'DEF', 'defense': 75, 'ctrl': 80, 'atk': 80, 'condition': {'energy': 0, 'injury': 0, 'risk': 0}})['id'] for i in range(8)]
                r = api.put(f'/teams/{t["id"]}/default-lineup', json={'goalkeeper': ids[0], 'outfield': ids[1:7], 'reserves': ids[7:]})
                self.assertEqual(r.status_code, 200, r.text)
            ref = post('/referees', {'name': 'William Ling', 'red': 1, 'yellow': 3, 'foul': 5})
            m = post('/matches', {'home': teams[0], 'away': teams[1], 'referee_id': ref['id'], 'minutes': [0,9,18,27,36,45,54,63,72,81], 'first_possession': 'home', 'second_half_possession': 'away', 'reserve_limit': 5, 'sub_limit': 5})
            path = f'/matches/{m["id"]}'
            r = api.post(path+'/start', json={'version': m['version']})
            self.assertEqual(r.status_code, 200, r.text)
            baseline = api.get(path).json()
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=CHROMIUM, headless=True, args=['--no-sandbox'])
                context = browser.new_context(viewport={'width': 1440, 'height': 1000})
                errors = []
                requests = []
                root = Path(__file__).resolve().parents[1]
                html = re.sub(r'<link[^>]+>|<script[^>]+></script>', '', (root/'web/index.html').read_text())
                # A navegação HTTP é bloqueada neste ambiente. A ponte usa a API real;
                # a persistência é verificada com um substituto síncrono do localStorage.
                def bridge(method, path, body):
                    requests.append((method, path))
                    res = api.request(method, path, content=body, headers={'content-type':'application/json'})
                    return {'status':res.status_code,'body':res.text}
                def open_page(hash_value, storage):
                    page = context.new_page()
                    page.on('pageerror', lambda exc: errors.append(str(exc)))
                    page.expose_function('testApi', bridge)
                    page.evaluate("""storage=>{Object.defineProperty(window,'localStorage',{configurable:true,value:{getItem:k=>storage[k]??null,setItem:(k,v)=>storage[k]=String(v)}});window.sidebarTestStorage=storage;window.fetch=async(path,options={})=>{const r=await window.testApi(options.method||'GET',path,options.body||null);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})}}""",storage)
                    page.evaluate('h=>location.hash=h',hash_value)
                    page.set_content(html)
                    page.add_style_tag(content=(root/'web/style.css').read_text())
                    page.add_script_tag(content=(root/'web/app.js').read_text())
                    return page
                page = open_page('match/'+m['id'], {})
                page.get_by_role('button', name='Mostrar mão e jogar').wait_for()
                sidebar = page.locator('#sidebar')
                toggle = page.locator('#menu-toggle')
                self.assertTrue(sidebar.is_visible())
                self.assertEqual(toggle.get_attribute('aria-expanded'), 'true')
                page.get_by_role('button', name='Mostrar mão e jogar').click()
                cards = page.locator('button.athlete')
                cards.first.wait_for()
                cards.first.click()
                page.locator('button.athlete.selected').wait_for()
                selected = page.locator('button.athlete.selected').inner_text()
                width = page.locator('main').bounding_box()['width']
                before = len(requests)
                toggle.click()
                self.assertFalse(sidebar.is_visible())
                self.assertEqual(toggle.get_attribute('aria-expanded'), 'false')
                self.assertEqual(toggle.inner_text(), 'Mostrar menu')
                self.assertGreater(page.locator('main').bounding_box()['width'], width+200)
                self.assertEqual(page.locator('button.athlete.selected').inner_text(), selected)
                self.assertEqual(len(requests), before)
                self.assertEqual(page.locator('.keeper-zone').count(), 2)
                if os.environ.get('TIKI_UI_SIDEBAR_SCREENSHOT'):
                    page.screenshot(path=os.environ['TIKI_UI_SIDEBAR_SCREENSHOT'], full_page=True)
                toggle.focus(); toggle.press('Enter')
                self.assertTrue(sidebar.is_visible())
                self.assertEqual(page.locator('button.athlete.selected').inner_text(), selected)
                toggle.click()
                stored=page.evaluate('()=>window.sidebarTestStorage')
                self.assertEqual(stored['tiki-taktiks.sidebar-collapsed'],'1')
                page.close(); page=open_page('match/'+m['id'],stored)
                sidebar=page.locator('#sidebar'); toggle=page.locator('#menu-toggle')
                page.get_by_role('button', name='Mostrar mão e jogar').wait_for()
                self.assertFalse(sidebar.is_visible())
                self.assertEqual(toggle.get_attribute('aria-expanded'), 'false')
                # A preferência persiste na navegação e em outra aba da mesma origem.
                page.evaluate('()=>location.hash="teams"')
                page.get_by_role('heading', name='Equipes', exact=True).wait_for()
                self.assertFalse(sidebar.is_visible())
                other = open_page('home',stored)
                other.get_by_role('heading', name='Visão geral', exact=True).wait_for()
                self.assertFalse(other.locator('#sidebar').is_visible())
                other.close()
                page.set_viewport_size({'width':390,'height':844})
                self.assertTrue(toggle.is_visible())
                toggle.click(); self.assertTrue(sidebar.is_visible())
                self.assertEqual(toggle.get_attribute('aria-expanded'), 'true')
                toggle.click(); self.assertFalse(sidebar.is_visible())
                toggle.click(); stored=page.evaluate('()=>window.sidebarTestStorage')
                self.assertEqual(stored['tiki-taktiks.sidebar-collapsed'],'0')
                page.close(); page=open_page('teams',stored); sidebar=page.locator('#sidebar')
                page.get_by_role('heading', name='Equipes', exact=True).wait_for()
                self.assertTrue(sidebar.is_visible())
                self.assertEqual(api.get(path).json(), baseline)
                self.assertFalse(errors, errors)
                context.close(); browser.close()
