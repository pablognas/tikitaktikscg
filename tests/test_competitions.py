"""Commit 01: synthetic data only, real API, legacy and new backups."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import data_import
from test_api import ApiTests as LegacyHelper
# Do not expose the imported TestCase to unittest discovery.
helpers = {name:getattr(LegacyHelper,name) for name in ('seed','draft','start','state','cmd','choose')}
del LegacyHelper


class CompetitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=str(Path(self.tmp.name)/'test.db'); self.c=TestClient(create_app(self.path)); self.teams={}; self.ids={}
    def tearDown(self): self.c.close(); self.tmp.cleanup()
    def call(self,method,url,body=None,status=200):
        r=self.c.request(method,url,**({} if body is None else {'json':body})); self.assertEqual(r.status_code,status,r.text); return r.json()
    def data(self): return self.call('GET','/data/export')['data']
    def setup_records(self):
        a,b=[self.call('POST','/teams',{'name':n,'country':'Teste'},201)['id'] for n in ('A','B')]
        c=self.call('POST','/competitions',{'name':'Liga de teste'},201)['id']
        e=self.call('POST','/editions',{'competition_id':c,'season':'1871'},201)['id']
        return a,b,c,e
    def test_crud_two_editions_and_stable_participation(self):
        a,b,c,e=self.setup_records(); e2=self.call('POST','/editions',{'competition_id':c,'season':'1872','points_win':2},201)['id']
        ps=self.call('PUT',f'/editions/{e}/participants',{'team_ids':[a,b]})['participants']
        self.assertEqual(self.call('PUT',f'/editions/{e}/participants',{'team_ids':[b,a]})['participants'],ps)
        self.call('PATCH',f'/competitions/{c}',{'name':'Renomeada'})
        r=self.call('PATCH',f'/editions/{e}',{'season':'1871-A','points_win':2}); self.assertEqual(r['participants'],ps)
        self.assertEqual(len(self.call('GET',f'/competitions/{c}')['editions']),2)
        self.assertEqual(self.call('GET',f'/editions/{e2}')['participants'],[])
        self.assertEqual(self.call('GET',f'/participations?edition_id={e}'),ps)
        keep=next(p for p in ps if p['team_id']==a)
        self.assertEqual(self.call('PUT',f'/editions/{e}/participants',{'team_ids':[a]})['participants'],[keep])
        self.assertEqual(self.call('GET','/matches'),[])
        with TestClient(create_app(self.path)) as reopened:
            self.assertEqual(reopened.get(f'/editions/{e}').json()['participants'],[keep])
            self.assertEqual(reopened.get(f'/competitions/{c}').json()['name'],'Renomeada')
    def test_validation_and_atomic_participants(self):
        a,b,c,e=self.setup_records(); self.call('PUT',f'/editions/{e}/participants',{'team_ids':[a]}); old=self.data()
        for invalid in ({'team_ids':[a,a]},{'team_ids':['']},{'team_ids':[True]}): self.call('PUT',f'/editions/{e}/participants',invalid,422)
        self.call('PUT',f'/editions/{e}/participants',{'team_ids':[b,'missing']},404)
        self.call('POST','/editions',{'competition_id':c,'season':'1871'},409)
        self.call('POST','/editions',{'competition_id':'missing','season':'x'},404)
        for invalid in (True,-1,2.5,'2',None): self.call('PATCH',f'/editions/{e}',{'points_win':invalid},422)
        self.call('PATCH',f'/editions/{e}',{'season':' '},422)
        self.call('PATCH',f'/editions/{e}',{'competition_id':c},422)
        self.call('PATCH',f'/competitions/{c}',{'id':'other'},422)
        self.call('POST','/competitions',{'name':' '},422)
        self.assertEqual(self.data(),old)
    def test_delete_dependency_protection(self):
        a,b,c,e=self.setup_records(); self.call('PUT',f'/editions/{e}/participants',{'team_ids':[a,b]})
        old=self.data(); self.call('DELETE',f'/competitions/{c}',status=409); self.call('DELETE',f'/editions/{e}',status=409); self.assertEqual(self.data(),old)
        self.call('PUT',f'/editions/{e}/participants',{'team_ids':[]}); self.call('DELETE',f'/editions/{e}'); self.call('DELETE',f'/competitions/{c}'); self.assertEqual(len(self.call('GET','/teams')),2)
        self.assertEqual(self.call('GET','/competitions'),[])
    def test_roundtrip_json_sqlite_and_merge_preview(self):
        a,b,c,e=self.setup_records(); self.call('PUT',f'/editions/{e}/participants',{'team_ids':[a,b]}); expected=self.data()
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/f'{fmt}.db')) as d:
                before=d.get('/data/export').json()['data']; self.assertEqual(d.post('/data/import',content=raw).status_code,200); self.assertEqual(d.get('/data/export').json()['data'],before)
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(d.get('/data/export').json()['data'],expected)
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(sum(r.json()['inserted'].values()),0)
                self.assertEqual(d.post('/data/import?mode=replace&preview=false',content=raw).status_code,409)
                r=d.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertIn('backup',r.json())
    def test_partial_orphans_conflicts_and_invalid_schema(self):
        a,b,c,e=self.setup_records(); self.call('PUT',f'/editions/{e}/participants',{'team_ids':[a]}); old=self.data()
        raw=self.c.get('/data/export?scope=participations').json(); p=raw['data']['participations'][0]
        for invalid in ({**p,'id':'new','team_id':'missing'},{**p,'id':'new'},{**p,'id':'new','edition_id':'missing'}):
            raw['data']['participations']=[invalid]; self.assertEqual(self.c.post('/data/import?preview=false',json=raw).status_code,422); self.assertEqual(self.data(),old)
        raw['data']['participations']=[{**p,'team_id':b}]; self.assertEqual(self.c.post('/data/import?preview=false',json=raw).status_code,409)
        raw=self.c.get('/data/export').json(); del raw['data']['editions']; self.assertEqual(self.c.post('/data/import?preview=false',json=raw).status_code,422)
        self.assertEqual(self.data(),old)
        with TestClient(create_app(Path(self.tmp.name)/'partial.db')) as d:
            for scope in ('teams','competitions','editions','participations'):
                r=d.post('/data/import?preview=false',content=self.c.get('/data/export?scope='+scope).content); self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(d.get('/data/export').json()['data'],old)
    def test_legacy_migration_and_import_active_game(self):
        self.seed(n=6); m=self.start(self.draft()); m=self.choose(m,'away'); before=self.data()
        legacy=self.call('GET','/data/export'); legacy['schema_version']=1; legacy['api_version']='0.9.0-dev.12'; legacy['data']={t:before[t] for t in data_import.LEGACY_TABLES}
        self.c.close()
        with closing(sqlite3.connect(self.path)) as db:
            for t in ('coaches','honours','results','fixtures','group_moves','competition_groups','participations','editions','competitions'): db.execute('DROP TABLE '+t)
            db.commit()
        raw=Path(self.path).read_bytes()
        self.c=TestClient(create_app(self.path)); self.assertEqual(self.data(),before)
        with TestClient(create_app(self.path)) as d: self.assertEqual(d.get('/data/export').json()['data'],before)
        self.assertEqual(self.state(m,'away')['choices'],m['choices'])
        for fmt,content in [('legacy-json',json.dumps(legacy).encode()),('legacy-sqlite',raw)]:
            with TestClient(create_app(Path(self.tmp.name)/f'{fmt}.db')) as d:
                c=d.post('/competitions',json={'name':'Existente'}).json(); r=d.post('/data/import?preview=false',content=content); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(d.get('/competitions').json(),[c])
                r=d.post('/data/import?mode=replace&preview=false&confirm=true',content=content); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(d.get('/data/export').json()['data'],before)
                saved=d.get(f'/matches/{m["id"]}?side=home').json(); self.assertEqual(saved['version'],m['version']); self.assertEqual(saved['choices'],{}); self.assertEqual(d.get(f'/matches/{m["id"]}?side=away').json()['choices'],m['choices'])
                res=d.post(f'/matches/{m["id"]}/commands',json={'version':saved['version'],'side':'home','action':'choose','data':{'player':saved['sides']['home']['hand'][0],'action':'ATK'}}); self.assertEqual(res.status_code,200,res.text)

for name,method in helpers.items(): setattr(CompetitionTests,name,method)
