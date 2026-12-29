"""Commit 03: manual fixtures, isolated agenda and administrative backups."""
import json, sqlite3, tempfile, unittest
from contextlib import closing
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import data_import

class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'test.db'; self.c=TestClient(create_app(self.path))
        self.a,self.b,self.d,self.out=[self.call('POST','/teams',{'name':n,'country':'Teste'},201)['id'] for n in 'ABCD']
        cid=self.call('POST','/competitions',{'name':'Liga teste'},201)['id']
        self.e,self.e2=[self.call('POST','/editions',{'competition_id':cid,'season':s},201)['id'] for s in ('1871','1872')]
        self.ps=self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.a,self.b,self.d]})['participants']
        self.call('PUT',f'/editions/{self.e2}/participants',{'team_ids':[self.a,self.out]})
        self.g1,self.g2=[self.call('POST','/competition_groups',{'edition_id':self.e,'name':n},201)['id'] for n in ('G1','G2')]
    def tearDown(self): self.c.close(); self.tmp.cleanup()
    def call(self,m,url,body=None,status=200):
        r=self.c.request(m,url,**({} if body is None else {'json':body})); self.assertEqual(r.status_code,status,r.text); return r.json()
    def data(self): return self.call('GET','/data/export')['data']
    def fixture(self,**kw):
        return self.call('POST','/fixtures',{'edition_id':self.e,'home_team_id':self.a,'away_team_id':self.b,**kw},201)
    def test_same_intergroup_repeated_pair_and_move(self):
        for p in self.ps: self.call('PUT',f'/participations/{p["id"]}/group',{'group_id':self.g2 if p['team_id']==self.d else self.g1})
        self.assertEqual(self.call('GET','/fixtures'),[])
        x=self.fixture(round='1',week=5); y=self.fixture(round='2',week=8); z=self.fixture(away_team_id=self.d,round='1',week=5)
        self.assertEqual(len({x['id'],y['id'],z['id']}),3)
        # Exact repetition is deliberate too, not deduplicated by pair or date.
        w=self.fixture(round='1',week=5); self.assertNotEqual(w['id'],x['id'])
        before=self.call('GET','/fixtures'); p=next(p for p in self.ps if p['team_id']==self.a)
        self.call('PUT',f'/participations/{p["id"]}/group',{'group_id':self.g2})
        self.assertEqual(self.call('GET','/fixtures'),before); self.assertEqual(self.call('GET','/matches'),[])
        with TestClient(create_app(self.path)) as d: self.assertEqual(d.get('/fixtures').json(),before)
    def test_edit_filter_cancel_delete(self):
        x=self.fixture(round='1',week=5); y=self.fixture(round='2',week=8); z=self.fixture(edition_id=self.e2,away_team_id=self.out)
        fid=x['id']; edit=self.call('PATCH',f'/fixtures/{fid}',{'home_team_id':self.b,'away_team_id':self.a,'round':'Final','week':None,'date':'1871-12-03','notes':'Campo neutro','status':'cancelled'})
        self.assertEqual(edit['id'],fid); self.assertEqual(self.call('GET',f'/fixtures/{fid}'),edit)
        self.assertEqual(self.call('GET',f'/fixtures?edition_id={self.e}&team_id={self.b}&round=Final&status=cancelled'),[edit])
        self.assertEqual(self.call('GET',f'/fixtures?edition_id={self.e}&status=scheduled'),[y]); self.assertEqual(self.call('GET',f'/fixtures?edition_id={self.e2}'),[z])
        self.call('PATCH',f'/fixtures/{fid}',{'status':'scheduled'}); self.call('DELETE',f'/fixtures/{fid}'); self.call('GET',f'/fixtures/{fid}',status=404)
        self.assertEqual(self.call('GET','/matches'),[])
    def test_invalid_and_dependency_rollback(self):
        x=self.fixture(); base=self.data(); body={'edition_id':self.e,'home_team_id':self.a,'away_team_id':self.b}
        for patch in ({'away_team_id':self.a},{'away_team_id':self.out},{'away_team_id':'missing'},{'week':True},{'week':0},{'week':'5'},{'date':'1871-02-30'},{'date':'18711201'},{'status':'finished'},{'round':'  '},{'score':{'home':1,'away':0}}):
            self.call('POST','/fixtures',{**body,**patch},422)
        self.call('POST','/fixtures',{**body,'edition_id':'missing'},404)
        for patch in ({'edition_id':self.e2},{'away_team_id':self.a},{'away_team_id':self.out},{'id':'new'}): self.call('PATCH',f'/fixtures/{x["id"]}',patch,422)
        self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.d]},409); self.call('DELETE',f'/editions/{self.e}',status=409)
        self.assertEqual(self.data(),base)
        self.call('DELETE',f'/fixtures/{x["id"]}'); self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.d]})
    def test_backup_roundtrip_partial_conflict(self):
        self.fixture(round='R1'); self.fixture(away_team_id=self.d,status='cancelled'); expected=self.data()
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/f'{fmt}.db')) as d:
                self.assertEqual(d.post('/data/import',content=raw).status_code,200); self.assertEqual(d.get('/fixtures').json(),[])
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get('/data/export').json()['data'],expected)
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.json()['inserted']['fixtures'],0); self.assertEqual(r.json()['skipped']['fixtures'],2)
                for change,status in [({'away_team_id':self.out,'id':'new'},422),({'week':True,'id':'new'},422),({'notes':'changed'},409)]:
                    p=self.call('GET','/data/export?scope=fixtures'); p['data']['fixtures']=[{**p['data']['fixtures'][0],**change}]; self.assertEqual(d.post('/data/import?preview=false',json=p).status_code,status); self.assertEqual(d.get('/data/export').json()['data'],expected)
        with TestClient(create_app(Path(self.tmp.name)/'partial.db')) as d:
            raw=self.c.get('/data/export?scope=fixtures').content; self.assertEqual(d.post('/data/import?preview=false',content=raw).status_code,422)
            for scope in data_import.TABLES:
                r=d.post('/data/import?preview=false',content=self.c.get('/data/export?scope='+scope).content); self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(d.get('/data/export').json()['data'],expected)
    def test_dev02_backup_and_migration(self):
        before=self.data(); legacy=self.call('GET','/data/export'); legacy['schema_version']=3; legacy['api_version']='0.10.0-dev.02'; legacy['data'].pop('fixtures'); legacy['data'].pop('results'); legacy['data'].pop('honours',None); legacy['data'].pop('coaches',None)
        p=Path(self.tmp.name)/'legacy.db'; p.write_bytes(self.c.get('/data/export?format=sqlite').content)
        with closing(sqlite3.connect(p)) as db: db.execute('DROP TABLE coaches'); db.execute('DROP TABLE honours'); db.execute('DROP TABLE results'); db.execute('DROP TABLE fixtures'); db.commit()
        raw=p.read_bytes()
        for _ in range(2):
            with TestClient(create_app(p)) as d: self.assertEqual(d.get('/data/export').json()['data'],before)
        for name,content in [('json',json.dumps(legacy).encode()),('sqlite',raw)]:
            with TestClient(create_app(Path(self.tmp.name)/f'old-{name}.db')) as d:
                r=d.post('/data/import?preview=false',content=content); self.assertEqual(r.status_code,200,r.text)
                r=d.post('/fixtures',json={'edition_id':self.e,'home_team_id':self.a,'away_team_id':self.b}); self.assertEqual(r.status_code,201,r.text)
                self.assertEqual(d.post('/data/import?mode=replace&preview=false',content=content).status_code,409)
                self.assertEqual(d.post('/data/import?mode=replace&preview=false&confirm=true',content=content).status_code,200)
                self.assertEqual(d.get('/data/export').json()['data'],before)
