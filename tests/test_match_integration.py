"""Commit 05: real API/engine transitions, linkage, legacy and atomic backups."""
import copy, json, sqlite3
from contextlib import closing
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import history, match_engine as game
from tiki.store import transaction
import test_api as base

class IntegrationTests(TestCase):
    setUp=base.ApiTests.setUp; tearDown=base.ApiTests.tearDown; call=base.ApiTests.call
    seed=base.ApiTests.seed; start=base.ApiTests.start; state=base.ApiTests.state; cmd=base.ApiTests.cmd
    step=base.ApiTests.step; choose=base.ApiTests.choose; extra_step=base.ApiTests.extra_step; extra_until=base.ApiTests.extra_until

    def setup_fixture(self):
        cid=self.call('POST','/competitions',{'name':'Liga'},201)['id']
        eid=self.call('POST','/editions',{'competition_id':cid,'season':'1872'},201)['id']
        self.call('PUT',f'/editions/{eid}/participants',{'team_ids':list(self.teams.values())})
        self.eid=eid
        return self.fixture()
    def fixture(self):
        return self.call('POST','/fixtures',{'edition_id':self.eid,'home_team_id':self.teams['home'],'away_team_id':self.teams['away'],'week':8,'round':'2'},201)['id']
    def draft(self,fid=None,**options):
        ref=self.call('POST','/referees',{'name':'Árbitro','red':1,'yellow':3,'foul':5},201)['id']
        self.body={'home':self.teams['home'],'away':self.teams['away'],'minutes':[0,9,18,27,36,45,54,63,72,81],'referee_id':ref,'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5,**options}
        if fid: self.body['fixture_id']=fid
        return self.call('POST','/matches',self.body,201)
    def data(self): return self.call('GET','/data/export')['data']
    def finish(self,m): return self.extra_until(m,lambda x:x['status']=='finished')
    def result(self,mid): return next(r for r in self.call('GET','/results') if r['match_id']==mid)
    def manual(self,fid,status=201):
        return self.call('POST','/results',{'fixture_id':fid,'edition_id':self.eid,'home_team_id':self.teams['home'],'away_team_id':self.teams['away'],'official_score':{'home':1,'away':0}},status)
    def assert_roundtrip(self,m):
        expected=self.data()
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/('copy-'+m['status']+'-'+fmt+'.db'))) as d:
                old=d.get('/data/export').json()['data']; r=d.post('/data/import',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get('/data/export').json()['data'],old)
                r=d.post('/data/import?mode=replace&confirm=true&preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(d.get('/data/export').json()['data'],expected)
                r=d.post('/data/import?preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(sum(r.json()['inserted'].values()),0)
                self.assertEqual(d.get('/matches/'+m['id']+'?side=home').json(),self.state(m,'home'))

    def test_linked_game_snapshot_and_atomic_final_command(self):
        self.seed(n=8); fid=self.setup_fixture(); m=self.draft(fid)
        self.assertEqual(m['competition'],'Liga'); self.assertEqual(m['fixture_id'],fid)
        self.call('POST','/matches',self.body,409); self.manual(fid,409)
        self.call('POST','/matches',{**self.body,'home':self.body['away'],'away':self.body['home']},422)
        self.call('PATCH','/fixtures/'+fid,{'status':'cancelled'},409); self.call('DELETE','/fixtures/'+fid,status=409)
        m=self.start(m); self.assertEqual(m['fixture_id'],fid); self.assertEqual(self.call('GET','/results'),[])
        self.assertEqual(self.call('GET',f'/editions/{self.eid}/standings')['result_count'],0)
        self.assert_roundtrip(m)
        # Real goal then advance with no further shots; failure of history persistence must undo final command and physical effects.
        m=self.extra_until(m,lambda x:x['phase']=='shoot')
        m=self.cmd(m,m['turn'],'shoot',{'use':True}); self.assertTrue(any(e['type']=='goal' for e in m['events']))
        for _ in range(300):
            before=self.data()
            try:
                with patch.object(history,'snapshot_result',side_effect=RuntimeError('injected failure')):
                    nxt=self.extra_step(m)
            except RuntimeError:
                self.assertEqual(self.data(),before); m=self.extra_step(m); break
            m=nxt
        self.assertEqual(m['status'],'finished'); r=self.result(m['id']); self.assertEqual(r['fixture_id'],fid); self.assertEqual(r['edition_id'],self.eid); self.assertEqual(r['season'],'1872'); self.assertEqual(r['week'],8)
        self.assertEqual(r['official_score'],m['official_score']); self.assertEqual(r['field_score'],m['score']); self.assertEqual(r['yellow_cards'],{'home':0,'away':0}); self.assertEqual(r['lineups']['home']['starters'][0]['player_id'],self.ids['home'][0]); self.assertEqual(r['lineups']['away']['reserves'][0]['player_id'],self.ids['away'][-1]); self.assertTrue(any(e['type']=='goal' and e['player_name'] for e in r['events']))
        self.assertEqual(self.call('PUT',f'/matches/{m["id"]}/fixture/{fid}'),r); self.assertEqual(len(self.call('GET','/results')),1)
        standings=self.call('GET',f'/editions/{self.eid}/standings'); self.assertEqual(standings['result_count'],1)
        for side,other in [('home','away'),('away','home')]:
            row=next(x for x in standings['general']['rows'] if x['team_id']==self.teams[side]); self.assertEqual((row['played'],row['goals_for'],row['goals_against']),(1,r['official_score'][side],r['official_score'][other]))
        self.assertEqual(self.call('GET',f'/editions/{self.eid}/standings'),standings)
        self.call('POST',f'/matches/{m["id"]}/commands',{'version':m['version']-1,'side':'home','action':'shoot','data':{'use':False}},409)
        self.assert_roundtrip(m)
        self.call('DELETE','/results/'+r['id']+'?confirm=true',status=409)
        self.call('DELETE',f'/matches/{m["id"]}?version={m["version"]}'); self.assertEqual(self.call('GET','/results/'+r['id']),{**r,'match_id':None})
        self.assertEqual(self.call('GET',f'/editions/{self.eid}/standings'),standings)

    def test_cancel_releases_fixture_and_manual_conflict(self):
        self.seed(n=6); fid=self.setup_fixture(); m=self.draft(fid); m=self.start(m)
        self.call('POST',f'/matches/{m["id"]}/cancel',{'version':m['version'],'reason':'Teste'}); self.assertEqual(self.call('GET','/results'),[]); self.assertIsNone(self.state(m).get('fixture_id'))
        r=self.manual(fid); self.call('POST','/matches',self.body,409)
        m=self.finish(self.start(self.draft())); avulsa=self.result(m['id']); before=self.data(); url=f'/matches/{m["id"]}/fixture/{fid}'
        self.call('PUT',url,status=409); self.assertEqual(self.data(),before)
        linked=self.call('PUT',url+'?confirm=true'); self.assertEqual(linked['id'],avulsa['id']); self.assertEqual(linked['fixture_id'],fid); self.assertEqual(len(self.call('GET','/results')),1)
        self.assertEqual(self.data()['players'],before['players']); self.assertEqual(self.call('PUT',url),linked)
        self.call('PUT',f'/matches/{m["id"]}/fixture/{self.fixture()}',status=409)
        self.call('GET','/results/'+r['id'],status=404)

    def test_wo_cards_and_legacy_snapshot_without_replaying(self):
        self.seed(n=6); fid=self.setup_fixture(); m=self.start(self.draft())
        m=self.cmd(m,'away','choose_player',{'player':self.ids['away'][0]}); m=self.step(m); m=self.cmd(m,'away','choose_action',{'action':'DEF'}); m=self.cmd(m,'home','choose_action',{'action':'ATK'})
        with patch.object(game.RNG,'randint',side_effect=[1,12]): m=self.cmd(m,'away','rough',{'use':True})
        self.assertEqual(m['status'],'finished'); r=self.result(m['id']); self.assertTrue(r['wo']); self.assertEqual(r['official_score'],{'home':3,'away':0}); self.assertEqual(r['field_score'],{'home':0,'away':0}); self.assertEqual(r['red_cards'],{'home':0,'away':1}); self.assertEqual(r['events'][0]['player_id'],self.ids['away'][0]); self.assertEqual(r['events'][0]['type'],'red_card')
        legacy=self.call('GET','/data/export'); legacy['schema_version']=6; legacy['data']['results']=[]; before=self.data(); legacy['data'].pop('honours',None); legacy['data'].pop('coaches',None)
        with TestClient(create_app(Path(self.tmp.name)/'legacy.db')) as d:
            res=d.post('/data/import',json=legacy); self.assertEqual(res.status_code,200,res.text); self.assertEqual(res.json()['generated_results'],1); self.assertEqual(d.get('/results').json(),[])
            res=d.post('/data/import?preview=false',json=legacy); self.assertEqual(res.status_code,200,res.text); self.assertEqual(d.get('/results').json(),[r]); self.assertEqual(d.get('/data/export').json()['data']['players'],before['players'])
            res=d.post('/data/import?preview=false',json=legacy); self.assertEqual(res.status_code,200,res.text); self.assertEqual(res.json()['generated_results'],0)
            linked=d.put(f'/matches/{m["id"]}/fixture/{fid}'); self.assertEqual(linked.status_code,200,linked.text); self.assertEqual(linked.json()['id'],r['id'])
        # A legacy file (no integration indexes or results) also migrates directly on startup.
        path=Path(self.tmp.name)/'old.sqlite'; path.write_bytes(self.c.get('/data/export?format=sqlite').content)
        with closing(sqlite3.connect(path)) as db, db: db.execute('DELETE FROM results'); db.execute('DROP INDEX results_match_unique'); db.execute('DROP INDEX matches_fixture_unique')
        for _ in range(2):
            with TestClient(create_app(path)) as d: self.assertEqual(d.get('/results').json(),[r])

    def test_yellow_and_penalty_goal_individual_snapshots(self):
        self.seed(n=8); fid=self.setup_fixture(); m=self.start(self.draft(fid))
        offender=self.ids['away'][0]
        m=self.cmd(m,'away','choose_player',{'player':offender}); m=self.step(m)
        m=self.cmd(m,'away','choose_action',{'action':'DEF'}); m=self.cmd(m,'home','choose_action',{'action':'ATK'})
        with patch.object(game.RNG,'randint',side_effect=[2,12]): m=self.cmd(m,'away','rough',{'use':True})
        self.assertEqual(m['phase'],'reorganize_penalty')
        for side in ('away','home'):
            m=self.cmd(m,side,'reorganize',{'hand':self.state(m,side)['sides'][side]['hand']})
        scorer=self.ids['home'][0]; m=self.cmd(m,'home','penalty',{'player':scorer})
        m=self.finish(m); r=self.result(m['id']); self.assertEqual(r['yellow_cards'],{'home':0,'away':1})
        yellow=next(e for e in r['events'] if e['type']=='yellow_card'); goal=next(e for e in r['events'] if e['type']=='goal')
        self.assertEqual(yellow['player_id'],offender); self.assertEqual(goal['player_id'],scorer)
        self.call('PATCH','/players/'+scorer,{'name':'Renamed'})
        self.call('POST','/players/'+offender+'/transfer',{'to_team_id':None,'reason':'Teste'}); self.call('DELETE','/players/'+offender)
        self.assertEqual(self.result(m['id']),r)

    def test_extra_time_shootout_and_import_conflicts(self):
        self.seed(n=6); fid=self.setup_fixture()
        for pid in self.ids['away']: self.call('PATCH','/players/'+pid,{'penalty_shot':[[1,2]]})
        m=self.start(self.draft(fid,extra_time_enabled=True,shootout_enabled=True))
        with patch.object(game.RNG,'choice',return_value='home'):
            m=self.extra_until(m,lambda x:x['phase']=='shootout')
        self.assertEqual(m['round'],14); self.assertEqual(self.call('GET','/results'),[])
        for _ in range(6):
            side=m['turn']; m=self.cmd(m,side,'shootout_kick',{'player':self.state(m,side)['shootout_available'][0]})
        r=self.result(m['id']); self.assertEqual(r['official_score'],{'home':0,'away':0}); self.assertEqual(r['regulation_score'],{'home':0,'away':0}); self.assertEqual(r['shootout_score'],{'home':3,'away':0}); self.assertEqual(r['events'],[])
        backup=self.call('GET','/data/export'); before=self.data()
        for mutate in (lambda b:b['data']['results'][0].update(match_id='absent'),lambda b:b['data']['matches'][0].update(fixture_id='absent'),lambda b:b['data']['results'].append({**b['data']['results'][0],'id':'dup'})):
            bad=copy.deepcopy(backup); mutate(bad); resp=self.c.post('/data/import?mode=replace&confirm=true&preview=false',json=bad); self.assertEqual(resp.status_code,422,resp.text); self.assertEqual(self.data(),before)
