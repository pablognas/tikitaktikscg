"""Browser regression for both historical squads via the real API."""
import os, re, shutil, tempfile, unittest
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
class HistoricalLineupUiTests(unittest.TestCase):
    def test_lineups_create_view_edit(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()['id']
            a,b=[post('/teams',{'name':n,'country':'Teste'}) for n in ('Equipe A','Equipe B')]
            p=post('/players',{'name':'Titular A','position':'ATA','team_id':a,'atk':60,'ctrl':50,'defense':40})
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge)
            page.evaluate("()=>{window.fetch=async(path,options={})=>{let body=options.body||null;if(body instanceof Blob)body=await body.text();const r=await window.testApi(options.method||'GET',path,body);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
            page.evaluate('()=>location.hash="matches"')
            page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            button=lambda name:page.get_by_role('button',name=name,exact=True)
            def save():
                button('Salvar').click(); page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            section=lambda side,role:page.locator(f'[data-lineup-side="{side}"][data-lineup-role="{role}"]')
            button('+ Resultado manual').click()
            page.get_by_label('Mandante',exact=True).select_option(a); page.get_by_label('Visitante',exact=True).select_option(b)
            page.get_by_label('Placar oficial — mandante').fill('0'); page.get_by_label('Placar oficial — visitante').fill('0')
            page.get_by_text('Escalações históricas (opcionais)',exact=True).click()
            for side,role,name,pid in [('home','starters','Titular A',p),('home','reserves','Reserva A',None),('away','starters','Titular B',None),('away','reserves','Reserva B',None)]:
                group=section(side,role); group.locator('.add-historical-player').click(); row=group.locator('.historical-lineup-player').last
                if pid: row.get_by_label('Jogador cadastrado (opcional)').select_option(pid); self.assertEqual(row.get_by_label('Nome histórico do jogador').input_value(),name)
                else: row.get_by_label('Nome histórico do jogador').fill(name)
            save(); r=api.get('/results').json()[0]; self.assertEqual(r['lineups']['home']['starters'][0]['player_id'],p); self.assertEqual(r['lineups']['away']['reserves'][0]['player_name'],'Reserva B')
            history=page.locator('.manual-history'); history.locator('summary').click(); history.get_by_text('Reserva B',exact=True).wait_for(); history.get_by_text('Titular A',exact=True).wait_for()
            self.assertEqual(api.delete('/players/'+p).status_code,200); button('Atualizar').click(); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            button('Corrigir resultado').click(); self.assertEqual(section('home','starters').locator('.historical-player-id').input_value(),p)
            section('home','reserves').locator('.lineup-known').uncheck()
            section('away','reserves').locator('.remove-historical-player').click()
            page.get_by_label('Confirmo a correção do resultado.').check(); save()
            r=api.get('/results').json()[0]; self.assertEqual(r['lineups']['home']['starters'][0]['player_name'],'Titular A'); self.assertIsNone(r['lineups']['home']['reserves']); self.assertEqual(r['lineups']['away']['reserves'],[])
            self.assertEqual(errors,[]); browser.close()
