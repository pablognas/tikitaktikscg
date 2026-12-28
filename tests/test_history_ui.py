"""Browser test using real API: historical scorers, cards and corrections."""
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
class HistoryUiTests(unittest.TestCase):
    def test_fixture_result_individual_events_and_history(self):
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'test.db')) as api, sync_playwright() as pw:
            def post(path,body):
                r=api.post(path,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()['id']
            a,b=[post('/teams',{'name':n,'country':'Teste'}) for n in ('Equipe A','Equipe B')]
            p=post('/players',{'name':'Atacante A','position':'ATA','team_id':a,'atk':60,'ctrl':50,'defense':40})
            cid=post('/competitions',{'name':'Liga Teste'}); eid=post('/editions',{'competition_id':cid,'season':'1872'})
            self.assertEqual(api.put(f'/editions/{eid}/participants',json={'team_ids':[a,b]}).status_code,200)
            fid=post('/fixtures',{'edition_id':eid,'home_team_id':a,'away_team_id':b,'week':5})
            browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox']); page=browser.new_page(viewport={'width':1366,'height':768}); errors=[]; page.on('pageerror',lambda exc:errors.append(str(exc)))
            def bridge(method,path,body):
                r=api.request(method,path,content=body,headers={'content-type':'application/json'}); return {'status':r.status_code,'body':r.text}
            page.expose_function('testApi',bridge)
            page.evaluate("()=>{window.fetch=async(path,options={})=>{let body=options.body||null;if(body instanceof Blob)body=await body.text();const r=await window.testApi(options.method||'GET',path,body);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}})};}")
            page.evaluate('ids=>location.hash="competitions/"+ids.join("/")',[cid,eid])
            page.set_content(re.sub(r'<link[^>]+>|<script[^>]+></script>','',(ROOT/'web/index.html').read_text())); page.add_style_tag(content=(ROOT/'web/style.css').read_text()); page.add_script_tag(content=(ROOT/'web/app.js').read_text())
            button=lambda name:page.get_by_role('button',name=name,exact=True)
            def save(label='Salvar'):
                button(label).click(); page.wait_for_selector('#modal',state='hidden'); page.wait_for_function("!document.body.hasAttribute('aria-busy')")
            button('Registrar resultado').click()
            page.get_by_label('Placar oficial — mandante').fill('2'); page.get_by_label('Placar oficial — visitante').fill('0')
            for kind,side,name,player in [('goal','home','Atacante A',p),('own_goal','away','Defensor histórico',None),('yellow_card','home','Atacante A',p),('red_card','away','Defensor histórico',None)]:
                button('+ Adicionar evento').click(); row=page.locator('.result-event').last
                row.get_by_label('Tipo de evento').select_option(kind); row.get_by_label('Equipe do jogador').select_option(side)
                if player: row.get_by_label('Jogador cadastrado (opcional)').select_option(player); self.assertEqual(row.get_by_label('Nome histórico do jogador').input_value(),name)
                else: row.get_by_label('Nome histórico do jogador').fill(name)
                row.get_by_label('Minuto (opcional)').fill('12')
            button('Usar eventos como totais de cartões').click(); self.assertEqual(page.get_by_label('Amarelos — mandante').input_value(),'1'); self.assertEqual(page.get_by_label('Vermelhos — visitante').input_value(),'1')
            save(); panel=page.locator('.fixture-panel'); panel.get_by_role('cell',name='Concluído 2 × 0').wait_for()
            r=api.get('/results').json()[0]; self.assertEqual(r['fixture_id'],fid); self.assertEqual(len(r['events']),4); self.assertEqual(r['events'][0]['player_id'],p)
            panel.get_by_label('Filtrar situação').select_option('completed'); self.assertEqual(panel.locator('.fixture-list > .table-wrap > table > tbody > tr').count(),1)
            page.get_by_role('link',name='Partidas e histórico').click(); history=page.locator('.manual-history'); history.get_by_text('Resultados oficiais (1)').wait_for()
            history.locator('summary').click(); history.get_by_text('Defensor histórico',exact=True).first.wait_for()
            button('Corrigir resultado').click(); page.locator('.result-event').last.get_by_role('button',name='Remover evento').click(); page.get_by_label('Vermelhos — visitante').fill(''); page.get_by_label('Confirmo a correção do resultado.').check(); save()
            r=api.get('/results').json()[0]; self.assertEqual(len(r['events']),3); self.assertIsNone(r['red_cards']['away'])
            button('+ Resultado manual').click(); page.get_by_label('Mandante',exact=True).select_option(b); page.get_by_label('Visitante',exact=True).select_option(a); page.get_by_label('Temporada (opcional)').fill('1871'); page.get_by_label('Placar oficial — mandante').fill('0'); page.get_by_label('Placar oficial — visitante').fill('0'); save()
            self.assertEqual(api.get('/results').json()[0]['season'],'1871'); self.assertEqual(api.get('/matches').json(),[])
            history.get_by_text('Resultados oficiais (2)').wait_for(); button('Excluir resultado').last.click(); page.get_by_label('Confirmo a exclusão do resultado.').check(); save('Excluir resultado definitivamente')
            self.assertEqual(len(api.get('/results').json()),1); self.assertEqual(len(api.get('/fixtures').json()),1)
            page.get_by_role('link',name='Importar / exportar').click(); page.locator('a[href="/data/export?format=json&scope=results"]').wait_for()
            self.assertEqual(errors,[]); browser.close()
