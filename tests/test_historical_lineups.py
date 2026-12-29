"""Commit 04.1: optional historical starting players and substitutes."""
import copy, json, sqlite3
from contextlib import closing
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
# Reuse the fixture setup, not the inherited test methods.
import unittest
import test_history

class HistoricalLineupTests(unittest.TestCase):
    setUp=test_history.HistoryTests.setUp
    tearDown=test_history.HistoryTests.tearDown
    call=test_history.HistoryTests.call
    data=test_history.HistoryTests.data
    result=test_history.HistoryTests.result
    events=test_history.HistoryTests.events

    def lineups(self):
        return {'home':{'starters':[{'player_id':self.p,'player_name':'Jogador histórico'},{'player_name':'Atleta antigo'}], 'reserves':[{'player_name':'Reserva antigo'}]},'away':{'starters':[{'player_name':'Visitante antigo'}],'reserves':[]}}

    def test_snapshot_transfer_delete_and_edit(self):
        before=self.call('GET','/players/'+self.p)
        r=self.result(fixture_id=self.f,edition_id=self.e,events=self.events(),lineups=self.lineups())
        self.assertEqual(r['lineups']['home']['starters'][0]['player_id'],self.p)
        self.assertEqual(r['lineups']['away']['reserves'],[])
        self.assertEqual(self.call('GET','/players/'+self.p),before)
        self.assertEqual(self.call('GET','/matches'),[])
        self.call('POST','/players/'+self.p+'/transfer',{'to_team_id':self.b,'reason':'Teste'})
        self.call('DELETE','/players/'+self.p)
        self.assertEqual(self.call('GET','/results/'+r['id']),r)
        new=copy.deepcopy(r['lineups']); new['away']['reserves']=[{'player_name':'Outro reserva'}]
        updated=self.call('PATCH','/results/'+r['id']+'?confirm=true',{'lineups':new})
        self.assertEqual(updated['lineups']['home'],r['lineups']['home'])
        self.assertEqual(updated['events'],r['events'])
        with TestClient(create_app(self.path)) as d:
            self.assertEqual(d.get('/results/'+r['id']).json(),updated)

    def test_unknown_empty_partial_and_validation(self):
        r=self.result(); self.assertEqual(r['lineups'],{s:{'starters':None,'reserves':None} for s in ('home','away')})
        r=self.result(lineups={'home':{'starters':[{'player_name':'Único conhecido'}],'reserves':[]}})
        self.assertEqual(r['lineups']['home']['reserves'],[]); self.assertIsNone(r['lineups']['away']['starters'])
        before=self.data(); p={'player_id':self.p,'player_name':'X'}
        for lineups in [{'home':{'starters':[p],'reserves':[p]}},{'home':{'starters':[p]},'away':{'reserves':[p]}},{'home':{'starters':[{'player_name':'X'}],'reserves':[{'player_name':' x '}]}},{'home':{'starters':[{'player_name':'  '}]}},{'home':{'starters':[{'player_name':'X','player_id':'missing'}]}},{'home':{'starters':True}},{'other':{}}]:
            response=self.c.post('/results',json={'home_team_id':self.a,'away_team_id':self.b,'official_score':{'home':0,'away':0},'lineups':lineups})
            self.assertIn(response.status_code,(404,422),response.text)
        self.assertEqual(self.data(),before)
        # Distinct known IDs may share names, and events can refer to unrecorded players.
        q=self.call('POST','/players',{'name':'X','position':'ATA','team_id':self.a,'atk':10,'ctrl':10,'defense':10},201)['id']
        self.result(lineups={'home':{'starters':[p,{'player_id':q,'player_name':'X'}]}},events=[{'side':'away','type':'goal','player_name':'Não listado'}])

    def test_backups_and_legacy_migration(self):
        r=self.result(lineups=self.lineups()); old=self.result(); before=self.data()
        self.call('DELETE','/players/'+self.p); before=self.data()
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/(fmt+'.db'))) as d:
                self.assertEqual(d.post('/data/import',content=raw).status_code,200); self.assertEqual(d.get('/results').json(),[])
                response=d.post('/data/import?preview=false',content=raw); self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(d.get('/data/export').json()['data'],before)
                response=d.post('/data/import?preview=false',content=raw); self.assertEqual(response.json()['skipped']['results'],2)
                bad=self.call('GET','/data/export?scope=results'); bad['data']['results'][0]['lineups']={'home':{'starters':[{'player_name':'X'},{'player_name':'X'}]}}
                self.assertEqual(d.post('/data/import?preview=false',json=bad).status_code,422)
                self.assertEqual(d.get('/data/export').json()['data'],before)
        legacy=self.call('GET','/data/export'); legacy['schema_version']=5; legacy['api_version']='0.10.0-dev.04'; legacy['data'].pop('honours',None); legacy['data'].pop('coaches',None)
        for row in legacy['data']['results']: row.pop('lineups')
        path=Path(self.tmp.name)/'old.db'; path.write_bytes(self.c.get('/data/export?format=sqlite').content)
        with closing(sqlite3.connect(path)) as db:
            for rid,data in db.execute('SELECT id,data FROM results').fetchall():
                d=json.loads(data); d.pop('lineups'); db.execute('UPDATE results SET data=? WHERE id=?',(json.dumps(d),rid))
            db.commit()
        raw=path.read_bytes()
        expected=copy.deepcopy(before)
        for row in expected['results']: row['lineups']={s:{'starters':None,'reserves':None} for s in ('home','away')}
        for _ in range(2):
            with TestClient(create_app(path)) as d: self.assertEqual(d.get('/data/export').json()['data'],expected)
        for fmt,content in [('legacyjson',json.dumps(legacy).encode()),('legacysqlite',raw)]:
            with TestClient(create_app(Path(self.tmp.name)/(fmt+'.db'))) as d:
                response=d.post('/data/import?preview=false',content=content); self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(d.get('/data/export').json()['data'],expected)
