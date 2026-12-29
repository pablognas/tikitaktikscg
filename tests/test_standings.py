"""Commit 06 acceptance tests, using only synthetic editions and official results."""
import json, sqlite3, tempfile, unittest
from pathlib import Path
from contextlib import closing
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki.competitions import DEFAULT_TIE_BREAKERS


class StandingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'test.db'; self.c=TestClient(create_app(self.path))
        self.teams={n:self.call('POST','/teams',{'name':n,'country':'Teste'},201)['id'] for n in 'ABCDX'}
        self.cid=self.call('POST','/competitions',{'name':'Liga teste'},201)['id']
        self.eid=self.edition('1872'); self.url=f'/editions/{self.eid}'
        self.ps={p['team_id']:p['id'] for p in self.call('GET',self.url)['participants']}
    def tearDown(self): self.c.close(); self.tmp.cleanup()
    def call(self,m,url,body=None,status=200):
        r=self.c.request(m,url,**({} if body is None else {'json':body})); self.assertEqual(r.status_code,status,r.text); return r.json()
    def edition(self,season):
        eid=self.call('POST','/editions',{'competition_id':self.cid,'season':season},201)['id']; self.call('PUT',f'/editions/{eid}/participants',{'team_ids':list(self.teams.values())}); return eid
    def result(self,h,a,gf,gc,**kw):
        return self.call('POST','/results',{'edition_id':self.eid,'home_team_id':self.teams[h],'away_team_id':self.teams[a],'official_score':{'home':gf,'away':gc},**kw},201)
    def table(self): return self.call('GET',self.url+'/standings')
    def row(self,n,data=None): return next(r for r in (self.table()['general'] if data is None else data)['rows'] if r['team_id']==self.teams[n])
    def group(self,name): return self.call('POST','/competition_groups',{'edition_id':self.eid,'name':name},201)['id']
    def move(self,n,g): self.call('PUT',f'/participations/{self.ps[self.teams[n]]}/group',{'group_id':g})
    def test_specification_example_and_recalculation(self):
        g1,g2=self.group('Grupo A'),self.group('Grupo B')
        for n in 'AB': self.move(n,g1)
        for n in 'CD': self.move(n,g2)
        rs=[self.result(h,a,gf,gc,week=i,yellow_cards={'home':1,'away':2},red_cards={'home':0,'away':0}) for i,(h,a,gf,gc) in enumerate([('A','B',2,1),('C','D',0,2),('A','C',1,1),('B','D',3,0),('A','D',2,0),('C','B',0,0)],1)]
        a=self.row('A'); keys=['points','played','wins','draws','losses','goals_for','goals_against','goal_difference','yellow_cards','red_cards','last_five']
        self.assertEqual([a[k] for k in keys],[7,3,2,1,0,5,2,3,3,0,['V','E','V']]); self.assertEqual(self.row('X')['played'],0)
        self.move('A',g2); t=self.table(); b=self.row('A',next(g for g in t['groups'] if g['id']==g2)); self.assertEqual([a[k] for k in keys],[b[k] for k in keys]); self.assertEqual(a['participation_id'],b['participation_id'])
        self.call('PATCH','/results/'+rs[4]['id']+'?confirm=true',{'official_score':{'home':0,'away':0}})
        self.assertEqual([self.row('A')[k] for k in keys[:8]],[5,3,1,2,0,3,2,1]); self.assertEqual(self.row('D')['points'],4)
        self.call('PATCH',self.url,{'points_win':2}); self.assertEqual(self.row('A')['points'],4)
        self.call('DELETE','/results/'+rs[4]['id']+'?confirm=true'); self.assertEqual(self.row('A')['played'],2); self.assertEqual(self.row('D')['played'],2)
        self.assertEqual(self.call('GET','/fixtures'),[]); self.assertEqual(self.call('GET','/matches'),[])
    def test_scope_wo_shootout_chronology_and_cards(self):
        other=self.edition('1873'); self.result('A','B',8,0,edition_id=other,week=1); self.result('A','B',9,0,edition_id=None,week=2)
        f=self.call('POST','/fixtures',{'edition_id':self.eid,'home_team_id':self.teams['A'],'away_team_id':self.teams['B'],'week':6},201)
        self.call('POST','/fixtures',{'edition_id':self.eid,'home_team_id':self.teams['A'],'away_team_id':self.teams['B'],'status':'cancelled'},201)
        self.result('A','B',0,3,fixture_id=f['id'],wo=True,field_score={'home':3,'away':1},yellow_cards={'home':2,'away':0})
        for i,gf,gc in [(5,2,2),(2,1,0),(4,0,1),(1,2,0),(3,1,1)]:
            self.result('A','B',gf,gc,week=i,shootout_score={'home':4,'away':3} if gf==gc else None,yellow_cards={'home':0,'away':0},red_cards={'home':0,'away':0})
        self.result('A','B',0,0,events=[{'side':'home','type':'yellow_card','player_name':'Atleta'},{'side':'home','type':'warning','player_name':'Atleta'}])
        a=self.row('A'); self.assertEqual(a['last_five'],['V','E','D','E','D']); self.assertEqual(a['played'],7); self.assertEqual(a['yellow_cards'],3); self.assertEqual(a['yellow_cards_complete_games'],6); self.assertEqual(a['red_cards_complete_games'],5); self.assertEqual(a['chronology_unknown_games'],1); self.assertTrue(a['chronology_incomplete']); self.assertEqual(a['goals_for'],6); self.assertEqual(a['goals_against'],7)
        self.assertEqual(self.table()['result_count'],7)
    def test_tiebreakers_balanced_multiway_and_missing(self):
        self.call('PATCH',self.url,{'tie_breakers':['head_to_head']})
        # All three have equal overall points after games against X.
        self.result('A','B',2,0); self.result('B','C',1,0); self.result('C','A',1,0)
        t=self.table(); self.assertEqual([r['team_name'] for r in t['general']['rows'][:3]],['A','C','B'])
        self.assertEqual([r['position'] for r in t['general']['rows'][:3]],[1,2,3])
        self.result('B','A',0,0); self.result('C','X',0,0)
        t=self.table(); self.assertTrue(any(s['reason']=='unbalanced_or_missing_matches' for s in t['general']['skipped_tiebreakers'])); self.assertEqual(self.row('B')['position'],self.row('C')['position']); self.assertTrue(self.row('B')['tied'])
    def test_incomplete_cards_and_config_validation(self):
        self.call('PATCH',self.url,{'tie_breakers':['yellow_cards','red_cards']})
        self.result('A','B',0,0,yellow_cards={'home':4,'away':None},red_cards={'home':0,'away':0}); self.assertTrue(self.row('A')['tied']); self.assertEqual(self.row('A')['position'],self.row('B')['position']); self.assertTrue(any(s['reason']=='incomplete_cards' for s in self.table()['general']['skipped_tiebreakers']))
        self.result('C','D',0,0,yellow_cards={'home':0,'away':2},red_cards={'home':0,'away':0}); self.assertEqual(self.row('A')['position'],self.row('D')['position'])
        self.call('PATCH',self.url,{'tie_breakers':['wins','wins']},422); self.call('PATCH',self.url,{'tie_breakers':['points']},422); self.call('PATCH',self.url,{'tie_breakers':[True]},422)
        self.call('PATCH',self.url,{'tie_breakers':[]}); self.assertEqual(self.table()['tie_breakers'],['points']); self.call('GET','/editions/unknown/standings',status=404)
    def test_backups_legacy_defaults_and_persistence(self):
        self.result('A','B',2,0,week=2); self.call('PATCH',self.url,{'tie_breakers':['goals_for','wins']}); expected=self.table()
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/f'{fmt}.db')) as d:
                self.assertEqual(d.post('/data/import',content=raw).status_code,200); self.assertEqual(d.get('/editions').json(),[])
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get(self.url+'/standings').json(),expected)
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(sum(r.json()['inserted'].values()),0)
        legacy=self.call('GET','/data/export'); legacy['schema_version']=7; legacy['data'].pop('honours',None); legacy['data'].pop('coaches',None)
        for e in legacy['data']['editions']: e.pop('tie_breakers')
        with TestClient(create_app(Path(self.tmp.name)/'legacy-json.db')) as d:
            r=d.post('/data/import?preview=false',json=legacy); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get(self.url).json()['tie_breakers'],DEFAULT_TIE_BREAKERS)
        old=Path(self.tmp.name)/'legacy-sqlite.db'; old.write_bytes(self.c.get('/data/export?format=sqlite').content)
        with closing(sqlite3.connect(old)) as db: db.execute("UPDATE editions SET data=json_remove(data,'$.tie_breakers')"); db.commit()
        for _ in range(2):
            with TestClient(create_app(old)) as d: self.assertEqual(d.get(self.url).json()['tie_breakers'],DEFAULT_TIE_BREAKERS); self.assertEqual(d.get(self.url+'/standings').json()['result_count'],1)
        with TestClient(create_app(self.path)) as d: self.assertEqual(d.get(self.url+'/standings').json(),expected)
