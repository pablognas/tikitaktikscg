"""Commit 07: explicit closure and independent historical titles."""
import tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki.store import transaction

class HonoursTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'test.db'; self.api=TestClient(create_app(self.path)); self.addCleanup(self.api.close)
        self.a,self.b,self.c=[self.call('POST','/teams',{'name':n,'country':'Teste'},201)['id'] for n in ('A','B','C')]
        self.cid=self.call('POST','/competitions',{'name':'Liga'},201)['id']
        self.eid=self.call('POST','/editions',{'competition_id':self.cid,'season':'1872'},201)['id']
        self.call('PUT',f'/editions/{self.eid}/participants',{'team_ids':[self.a,self.b]})
    def call(self,method,path,body=None,status=200):
        r=self.api.request(method,path,json=body); self.assertEqual(r.status_code,status,r.text); return r.json()
    def result(self,**kw):
        return {'edition_id':self.eid,'home_team_id':self.a,'away_team_id':self.b,'official_score':{'home':2,'away':0},**kw}
    def close(self,tid=None,status=200,**kw):
        return self.call('POST',f'/editions/{self.eid}/close',{'team_id':tid or self.a,'confirm':True,**kw},status)
    def reopen(self): return self.call('POST',f'/editions/{self.eid}/reopen',{'confirm':True})
    def historical(self,**kw): return {'team_id':self.a,'competition_name':'Cupp','season':'1870',**kw}
    def test_no_automatic_title_and_reopen_reconfirm(self):
        rid=self.call('POST','/results',self.result(),201)['id']
        self.assertEqual(self.call('GET','/honours'),[])
        self.close(confirm=False,status=409); self.close(self.c,status=422)
        h=self.close(); self.assertEqual(h['team_id'],self.a); self.close(status=409)
        self.call('PATCH',f'/results/{rid}?confirm=true',{'official_score':{'home':0,'away':2}},409)
        self.call('DELETE',f'/results/{rid}?confirm=true',status=409)
        self.call('PATCH',f'/editions/{self.eid}',{'points_win':2},409)
        self.call('PUT',f'/editions/{self.eid}/participants',{'team_ids':[self.a,self.b,self.c]},409)
        self.call('POST','/competition_groups',{'edition_id':self.eid,'name':'G'},409)
        self.call('POST','/fixtures',{'edition_id':self.eid,'home_team_id':self.a,'away_team_id':self.b},409)
        self.call('POST','/results',self.result(),409)
        self.call('DELETE',f'/honours/{h["id"]}?confirm=true',status=409)
        self.call('POST',f'/editions/{self.eid}/reopen',{'confirm':False},409)
        self.assertTrue(self.reopen()['withdrawn'])
        self.call('PATCH',f'/results/{rid}?confirm=true',{'official_score':{'home':0,'away':2}})
        h2=self.close(self.b); self.assertEqual(h2['id'],h['id']); self.assertEqual(len(self.call('GET','/honours')),1); self.assertFalse(h2['withdrawn'])
        with TestClient(create_app(self.path)) as api: self.assertEqual(api.get('/honours').json(),[h2])
    def test_historical_correction_and_deduplication(self):
        h=self.call('POST','/honours',self.historical(),201); self.assertIsNone(h['edition_id'])
        self.call('POST','/honours',self.historical(team_id=self.b,competition_name='  cupp  '),409)
        self.call('PATCH',f'/honours/{h["id"]}',self.historical(team_id=self.b),409)
        self.call('PATCH',f'/honours/{h["id"]}?confirm=true',self.historical(team_id=self.b)); self.assertEqual(self.call('GET','/honours?team_id='+self.b)[0]['id'],h['id'])
        self.assertEqual(self.call('GET','/fixtures'),[]); self.assertEqual(self.call('GET','/results'),[])
        self.call('DELETE',f'/honours/{h["id"]}?confirm=true'); self.assertEqual(self.call('GET','/honours'),[])
    def test_reuse_and_conflicting_title(self):
        h=self.call('POST','/honours',self.historical(team_id=self.b,competition_name='Liga',season='1872'),201)
        self.call('POST','/results',self.result(),201)
        self.close(status=409)
        self.call('PATCH',f'/honours/{h["id"]}?confirm=true',self.historical(competition_id=self.cid,season='1872'))
        self.assertEqual(self.close()['id'],h['id']); self.assertEqual(len(self.call('GET','/honours')),1)
    def test_pending_tie_and_override(self):
        fid=self.call('POST','/fixtures',{'edition_id':self.eid,'home_team_id':self.a,'away_team_id':self.b},201)['id']
        self.close(status=409,notes='Histórico')
        self.call('PATCH',f'/fixtures/{fid}',{'status':'cancelled'})
        self.close(status=422); self.close(notes='Campeão histórico confirmado pelo regulamento')
        self.assertEqual(self.call('GET','/results'),[])
    def test_backups_preview_merge_replace_and_scope(self):
        self.call('POST','/results',self.result(),201); self.close(); self.call('POST','/honours',self.historical(),201)
        data=self.call('GET','/data/export'); self.assertEqual(data['schema_version'],12)
        self.assertEqual(len(self.call('GET','/data/export?scope=honours')['data']['honours']),2)
        for raw in (self.api.get('/data/export').content,self.api.get('/data/export?format=sqlite').content):
            with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'restored.db')) as dest:
                r=dest.post('/data/import',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(dest.get('/honours').json(),[])
                r=dest.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(dest.get('/honours').json(),data['data']['honours'])
                r=dest.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(r.json()['skipped']['honours'],2)
                r=dest.post('/data/import?preview=false&mode=replace&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(dest.get('/honours').json(),data['data']['honours'])
        partial=self.call('GET','/data/export?scope=results'); partial['data']['results'][0]['id']='newresult'
        r=self.api.post('/data/import?preview=false',json=partial); self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(self.call('GET','/data/export')['data'],data['data'])
        orphan=self.call('GET','/data/export?scope=honours'); orphan['data']['honours']=[{**orphan['data']['honours'][0],'id':'orphan','team_id':'missing'}]
        self.assertGreaterEqual(self.api.post('/data/import?preview=false',json=orphan).status_code,400)
        legacy=data.copy(); legacy['schema_version']=8; legacy['data']={k:v for k,v in data['data'].items() if k not in ('honours','coaches')}
        with tempfile.TemporaryDirectory() as tmp, TestClient(create_app(Path(tmp)/'legacy.db')) as dest:
            r=dest.post('/data/import?preview=false',json=legacy); self.assertEqual(r.status_code,200,r.text); self.assertEqual(dest.get('/honours').json(),[]); self.assertEqual(dest.get('/results').json(),self.call('GET','/results'))
