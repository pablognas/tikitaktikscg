"""Commit 02 — synthetic competition groups, identity, history and portability."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import data_import


class GroupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'test.db'; self.c=TestClient(create_app(self.path))
        self.a,self.b,self.c_team,self.d=[self.call('POST','/teams',{'name':n,'country':'Teste'},201)['id'] for n in 'ABCD']
        cid=self.call('POST','/competitions',{'name':'Liga sintética'},201)['id']
        self.e,self.e2=[self.call('POST','/editions',{'competition_id':cid,'season':s},201)['id'] for s in ('1871','1872')]
        self.ps=self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.a,self.b,self.c_team,self.d]})['participants']
        self.p=next(p['id'] for p in self.ps if p['team_id']==self.a)
        self.g1=self.group('Grupo 1',order=10); self.g2=self.group('Grupo 2',order=20); self.other=self.group('Grupo 1',self.e2)
    def tearDown(self): self.c.close(); self.tmp.cleanup()
    def call(self,method,url,body=None,status=200):
        r=self.c.request(method,url,**({} if body is None else {'json':body})); self.assertEqual(r.status_code,status,r.text); return r.json()
    def group(self,name,eid=None,order=0):
        return self.call('POST','/competition_groups',{'edition_id':eid or self.e,'name':name,'visual_order':order},201)['id']
    def move(self,gid,pid=None,status=200): return self.call('PUT',f'/participations/{pid or self.p}/group',{'group_id':gid},status)
    def data(self): return self.call('GET','/data/export')['data']
    def history(self): return self.call('GET',f'/group_moves?participation_id={self.p}')
    def test_manual_distribution_identity_and_order(self):
        self.assertTrue(all(p['group_id'] is None for p in self.ps)); original=self.data()['participations']
        for p in self.ps: self.move(self.g1 if p['team_id'] in (self.a,self.b) else self.g2,p['id'])
        before=self.data(); self.assertEqual(self.move(self.g2)['id'],self.p)
        now=self.call('GET',f'/editions/{self.e}'); self.assertEqual(len(now['participants']),4)
        self.assertEqual([p['team_id'] for p in now['participants'] if p['group_id']==self.g1],[self.b])
        self.assertEqual({p['team_id'] for p in now['participants'] if p['group_id']==self.g2},{self.a,self.c_team,self.d})
        self.assertEqual(self.data()['participations'],original); self.assertEqual(before['matches'],self.data()['matches']); self.assertEqual(self.call('GET','/matches'),[])
        self.assertEqual([(m['from_group_id'],m['to_group_id'],m['sequence']) for m in self.history()],[(None,self.g1,1),(self.g1,self.g2,2)])
        self.call('PATCH',f'/competition_groups/{self.g2}',{'name':'Final','visual_order':0}); self.assertEqual([g['id'] for g in self.call('GET',f'/competition_groups?edition_id={self.e}')],[self.g2,self.g1]); self.assertEqual(len(self.history()),2)
        self.move(None); self.move(None); self.assertEqual(len(self.history()),3)
        self.assertEqual(self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.d,self.a,self.b,self.c_team]})['participants'],self.call('GET',f'/participations?edition_id={self.e}'))
        with TestClient(create_app(self.path)) as reopened:
            self.assertEqual(reopened.get(f'/group_moves?participation_id={self.p}').json(),self.history()); self.assertEqual(reopened.get('/data/export').json()['data'],self.data())
    def test_invalid_group_move_and_deletion_protection(self):
        self.move(self.g1); before=self.data()
        self.move(self.other,status=422); self.move('missing',status=404); self.move(True,status=422); self.move(self.g2,'missing',404)
        for body,status in [({'edition_id':self.e,'name':'grupo 1'},409),({'edition_id':self.e,'name':'  '},422),({'edition_id':self.e,'name':'Novo','visual_order':True},422),({'edition_id':'missing','name':'Novo'},404)]: self.call('POST','/competition_groups',body,status)
        self.call('PATCH',f'/competition_groups/{self.g1}',{'edition_id':self.e2},422)
        self.call('PATCH',f'/competition_groups/{self.g2}',{'name':'GRUPO 1'},409)
        self.call('DELETE',f'/competition_groups/{self.g1}',status=409)
        self.call('DELETE',f'/editions/{self.e2}',status=409)
        self.call('PUT',f'/editions/{self.e}/participants',{'team_ids':[self.b]},409); self.assertEqual(self.data(),before)
        self.move(None); self.call('DELETE',f'/competition_groups/{self.g1}',status=409)
        self.call('DELETE',f'/competition_groups/{self.other}'); self.call('DELETE',f'/editions/{self.e2}')
    def test_roundtrip_and_partial_exports(self):
        self.move(self.g1); self.move(self.g2); self.move(None); expected=self.data()
        for fmt in ('json','sqlite','partial'):
            with TestClient(create_app(Path(self.tmp.name)/f'{fmt}.db')) as d:
                raw=self.c.get('/data/export?format='+fmt).content if fmt!='partial' else None
                if raw:
                    initial=d.get('/data/export').json()['data']; r=d.post('/data/import',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get('/data/export').json()['data'],initial)
                    r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text)
                    r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(sum(r.json()['inserted'].values()),0)
                    self.assertEqual(d.post('/data/import?mode=replace&preview=false',content=raw).status_code,409)
                    r=d.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertIn('backup',r.json())
                else:
                    for scope in ('teams','competitions','editions','participations','competition_groups','group_moves'):
                        r=d.post('/data/import?preview=false',content=self.c.get('/data/export?scope='+scope).content); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(d.get('/data/export').json()['data'],expected); self.assertEqual(d.get('/participations').json(),self.call('GET','/participations'))
    def test_invalid_history_rollback(self):
        self.move(self.g1); self.move(self.g2); self.move(None); raw=self.call('GET','/data/export')
        with TestClient(create_app(Path(self.tmp.name)/'invalid.db')) as d:
            before=d.get('/data/export').json()['data']
            variants=[lambda ms:ms[0].update(sequence=8),lambda ms:ms[0].update(to_group_id=self.other),lambda ms:ms[0].update(to_group_id='missing'),lambda ms:ms[0].update(to_group_id=None,from_group_id=None),lambda ms:ms[0].update(created_at='sem data'),lambda ms:ms[0].update(sequence=True),lambda ms:ms.pop(0)]
            for change in variants:
                bad=json.loads(json.dumps(raw)); bad['data']['group_moves'].sort(key=lambda m:m['sequence']); change(bad['data']['group_moves']); r=d.post('/data/import?preview=false',json=bad); self.assertEqual(r.status_code,422,r.text); self.assertEqual(d.get('/data/export').json()['data'],before)
            r=d.post('/data/import?preview=false',json=raw); self.assertEqual(r.status_code,200,r.text)
            partial=self.call('GET','/data/export?scope=group_moves'); partial['data']['group_moves'][0]['created_at']='2026-01-01T00:00:00+00:00'; self.assertEqual(d.post('/data/import?preview=false',json=partial).status_code,409); self.assertEqual(d.get('/data/export').json()['data'],self.data())
    def test_dev01_migration_and_backups(self):
        # Reproduce the actual dev.01 table set (unchanged original eight tables).
        before=self.data(); legacy=self.call('GET','/data/export'); legacy['schema_version']=2; legacy['api_version']='0.10.0-dev.01'; legacy['data']={t:before[t] for t in data_import.V2_TABLES}
        legacy_path=Path(self.tmp.name)/'legacy.db'; legacy_path.write_bytes(self.c.get('/data/export?format=sqlite').content)
        with closing(sqlite3.connect(legacy_path)) as db:
            db.execute('DROP TABLE coaches'); db.execute('DROP TABLE honours'); db.execute('DROP TABLE results'); db.execute('DROP TABLE fixtures'); db.execute('DROP TABLE group_moves'); db.execute('DROP TABLE competition_groups'); db.commit()
        raw=legacy_path.read_bytes(); expected={**legacy['data'],'competition_groups':[],'group_moves':[],'fixtures':[],'results':[],'honours':[],'coaches':[]}
        for _ in range(2):
            with TestClient(create_app(legacy_path)) as d:
                self.assertEqual(d.get('/data/export').json()['data'],expected); self.assertTrue(all(p['group_id'] is None for p in d.get('/participations').json()))
        for name,content in [('json',json.dumps(legacy).encode()),('sqlite',raw)]:
            with TestClient(create_app(Path(self.tmp.name)/f'legacy-{name}.db')) as d:
                r=d.post('/data/import?preview=false',content=content); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get('/data/export').json()['data'],expected)
                r=d.post('/competition_groups',json={'edition_id':self.e,'name':'Novo'}); self.assertEqual(r.status_code,201,r.text)
                self.assertEqual(d.put(f'/participations/{self.p}/group',json={'group_id':r.json()['id']}).status_code,200)
                r=d.post('/data/import?mode=replace&preview=false&confirm=true',content=content); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get('/data/export').json()['data'],expected)
