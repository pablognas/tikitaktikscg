"""Commit 04: official results and historical individual event snapshots."""
import json, sqlite3, tempfile, unittest
from pathlib import Path
from contextlib import closing
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import data_import

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'test.db'; self.c=TestClient(create_app(self.path))
        self.a,self.b,self.x=[self.call('POST','/teams',{'name':n,'country':'Teste'},201)['id'] for n in 'ABX']
        cid=self.call('POST','/competitions',{'name':'Liga'},201)['id']
        self.e=self.call('POST','/editions',{'competition_id':cid,'season':'1872'},201)['id']
        self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.a,self.b]})
        self.f=self.call('POST','/fixtures',{'edition_id':self.e,'home_team_id':self.a,'away_team_id':self.b,'week':5},201)['id']
        self.p=self.call('POST','/players',{'name':'Jogador histórico','team_id':self.a,'position':'ATA','atk':80,'ctrl':70,'defense':30,'condition':{'energy':2,'injury':1,'risk':0}},201)['id']
    def tearDown(self): self.c.close(); self.tmp.cleanup()
    def call(self,m,url,body=None,status=200):
        r=self.c.request(m,url,**({} if body is None else {'json':body})); self.assertEqual(r.status_code,status,r.text); return r.json()
    def data(self): return self.call('GET','/data/export')['data']
    def result(self,status=201,**kw):
        return self.call('POST','/results',{'home_team_id':self.a,'away_team_id':self.b,'official_score':{'home':2,'away':1},**kw},status)
    def events(self):
        return [{'side':'home','type':'goal','player_id':self.p,'player_name':'Jogador histórico','minute':12}, {'side':'away','type':'own_goal','player_name':'Defensor antigo'}, {'side':'away','type':'goal','player_name':'Atacante antigo'}, {'side':'home','type':'yellow_card','player_id':self.p,'player_name':'Jogador histórico','minute':20}, {'side':'home','type':'yellow_card','player_id':self.p,'player_name':'Jogador histórico','minute':30}, {'side':'home','type':'red_card','player_id':self.p,'player_name':'Jogador histórico','minute':31}, {'side':'away','type':'warning','player_name':'Atacante antigo'}]
    def test_historical_details_transfer_delete_and_no_physical_effect(self):
        before=self.call('GET','/players/'+self.p)
        r=self.result(fixture_id=self.f,edition_id=self.e,week=5,events=self.events(),yellow_cards={'home':2,'away':0},red_cards={'home':1,'away':None})
        self.assertEqual(r['season'],'1872'); self.assertEqual(r['red_cards']['away'],None); self.assertEqual(r['yellow_cards']['away'],0)
        self.assertEqual(self.call('GET','/players/'+self.p),before); self.assertEqual(self.call('GET','/matches'),[])
        self.call('POST','/players/'+self.p+'/transfer',{'to_team_id':self.b,'reason':'Teste'}); self.call('DELETE','/players/'+self.p)
        self.assertEqual(self.call('GET','/results/'+r['id']),r)
        corrected=self.call('PATCH','/results/'+r['id']+'?confirm=true',{'notes':'Corrigido'}); self.assertEqual(corrected['events'],r['events'])
        with TestClient(create_app(self.path)) as d: self.assertEqual(d.get('/results').json(),[corrected])
    def test_partial_unknown_and_chronology(self):
        last=self.result(season='1872',week=12,events=[{'side':'home','type':'goal','player_name':'Nome livre'}])
        first=self.result(season='1871',week=25,competition_name='Cupp antiga')
        middle=self.result(season='1872',week=5,official_score={'home':0,'away':0},yellow_cards={'home':0})
        unknown=self.result()
        self.assertEqual([r['id'] for r in self.call('GET','/results')],[first['id'],middle['id'],last['id'],unknown['id']])
        self.assertEqual(last['yellow_cards'],{'home':None,'away':None}); self.assertEqual(middle['yellow_cards'],{'home':0,'away':None})
        self.assertEqual(len(self.call('GET','/results?team_id='+self.b)),4)
        self.assertEqual(self.call('GET','/results?edition_id='+self.e),[])
    def test_fixture_unique_protection_and_correction(self):
        r=self.result(fixture_id=self.f,edition_id=self.e); rid=r['id']; before=self.data()
        self.result(409,fixture_id=self.f,edition_id=self.e)
        self.result(422,fixture_id=self.f,edition_id=self.e,home_team_id=self.b,away_team_id=self.a)
        self.call('PATCH','/fixtures/'+self.f,{'status':'cancelled'},409); self.call('DELETE','/fixtures/'+self.f,status=409)
        self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.a]},409)
        self.call('PATCH','/results/'+rid,{'notes':'sem confirmação'},409); self.call('DELETE','/results/'+rid,status=409)
        self.assertEqual(self.data(),before)
        self.call('PATCH','/results/'+rid+'?confirm=true',{'official_score':{'home':0,'away':0}})
        self.call('DELETE','/results/'+rid+'?confirm=true'); self.assertEqual(self.call('GET','/results'),[])
        self.call('PATCH','/fixtures/'+self.f,{'status':'cancelled'}); self.result(409,fixture_id=self.f,edition_id=self.e)
        self.call('DELETE','/fixtures/'+self.f)
    def test_validation_and_wo_shootout(self):
        before=self.data()
        for patch in ({'official_score':{'home':True,'away':0}}, {'official_score':{'home':-1,'away':0}}, {'week':True},{'date':'1872-02-30'},{'away_team_id':self.a},{'edition_id':self.e,'away_team_id':self.x},{'events':[{'side':'home','type':'goal','player_name':' '} ]},{'events':self.events(),'yellow_cards':{'home':1}},{'events':self.events(),'official_score':{'home':1,'away':1}},{'events':[{'side':'away','type':'red_card','player_name':'X','minute':True}]},{'shootout_score':{'home':4,'away':3}},{'origin':'played'},{'match_id':'fake'}): self.result(422,**patch)
        self.assertEqual(self.data(),before)
        wo=self.result(official_score={'home':0,'away':3},wo=True,field_score={'home':2,'away':1},events=self.events()); self.assertEqual(wo['official_score'],{'home':0,'away':3})
        shoot=self.result(official_score={'home':1,'away':1},regulation_score={'home':0,'away':0},shootout_score={'home':5,'away':4}); self.assertEqual(shoot['official_score'],{'home':1,'away':1})
    def test_import_export_and_rollback(self):
        self.result(fixture_id=self.f,edition_id=self.e,events=self.events()); self.result(); expected=self.data()
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/(fmt+'.db'))) as d:
                self.assertEqual(d.post('/data/import',content=raw).status_code,200); self.assertEqual(d.get('/results').json(),[])
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get('/data/export').json()['data'],expected)
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.json()['skipped']['results'],2)
                partial=self.call('GET','/data/export?scope=results'); linked=next(r for r in partial['data']['results'] if r['fixture_id']); partial['data']['results']=[{**linked,'id':'duplicate'}]
                self.assertEqual(d.post('/data/import?preview=false',json=partial).status_code,422)
                partial['data']['results']=[{**linked,'notes':'conflito'}]; self.assertEqual(d.post('/data/import?preview=false',json=partial).status_code,409)
                self.assertEqual(d.get('/data/export').json()['data'],expected)
        with TestClient(create_app(Path(self.tmp.name)/'partial.db')) as d:
            self.assertEqual(d.post('/data/import?preview=false',content=self.c.get('/data/export?scope=results').content).status_code,422)
            for t in data_import.TABLES:
                r=d.post('/data/import?preview=false',content=self.c.get('/data/export?scope='+t).content); self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(d.get('/data/export').json()['data'],expected)
    def test_legacy_schema4_restore_and_migration(self):
        before=self.data(); legacy=self.call('GET','/data/export'); legacy['schema_version']=4; legacy['api_version']='0.10.0-dev.03'; legacy['data'].pop('results'); legacy['data'].pop('honours',None); legacy['data'].pop('coaches',None)
        p=Path(self.tmp.name)/'legacy.db'; p.write_bytes(self.c.get('/data/export?format=sqlite').content)
        with closing(sqlite3.connect(p)) as db: db.execute('DROP TABLE coaches'); db.execute('DROP TABLE honours'); db.execute('DROP TABLE results'); db.commit()
        raw=p.read_bytes()
        for _ in range(2):
            with TestClient(create_app(p)) as d: self.assertEqual(d.get('/data/export').json()['data'],before)
        for name,content in [('json',json.dumps(legacy).encode()),('sqlite',raw)]:
            with TestClient(create_app(Path(self.tmp.name)/f'old-{name}.db')) as d:
                r=d.post('/data/import?preview=false',content=content); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(d.get('/data/export').json()['data'],before)
                r=d.post('/results',json={'home_team_id':self.a,'away_team_id':self.b,'official_score':{'home':1,'away':0}}); self.assertEqual(r.status_code,201,r.text)
                self.assertEqual(d.post('/data/import?mode=replace&preview=false',content=content).status_code,409)
                self.assertEqual(d.post('/data/import?mode=replace&preview=false&confirm=true',content=content).status_code,200)
                self.assertEqual(d.get('/data/export').json()['data'],before)
