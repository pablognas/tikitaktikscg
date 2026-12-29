"""Commit 08 — institutional profile, historical stats, filtering and backups."""
import tempfile, unittest, copy
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki.store import transaction, dump, load
from tiki import history
import test_match_integration as integration

class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'profile.db'; self.api=TestClient(create_app(self.path)); self.addCleanup(self.api.close)
        self.a,self.b,self.c=[self.call('POST','/teams',{'name':n,'country':'Teste'},201)['id'] for n in ('Alfa','Beta','Gama')]
        self.liga,self.cupp=[self.call('POST','/competitions',{'name':n},201)['id'] for n in ('Liga','Cupp')]
        self.e,self.f=[self.call('POST','/editions',{'competition_id':cid,'season':'1872'},201)['id'] for cid in (self.liga,self.cupp)]
        for eid in (self.e,self.f): self.call('PUT',f'/editions/{eid}/participants',{'team_ids':[self.a,self.b,self.c]})
        self.p=self.player('Camisa 9','ATA',self.a); self.q=self.player('Reserva','DEF',self.a); self.g=self.player('Goleiro','GOL',self.a)
    def call(self,method,path,body=None,status=200):
        r=self.api.request(method,path,json=body); self.assertEqual(r.status_code,status,r.text); return r.json()
    def player(self,name,pos,team):
        return self.call('POST','/players',{'name':name,'position':pos,'team_id':team,'atk':3,'ctrl':2,'defense':1},201)['id']
    def entry(self,p,name='Nome antigo'): return {'player_id':p,'player_name':name}
    def result(self,home=None,away=None,eid=None,score=(2,1),week=1,**kw):
        return self.call('POST','/results',{'home_team_id':home or self.a,'away_team_id':away or self.b,'edition_id':eid,'official_score':dict(zip(('home','away'),score)),'season':'1872','week':week,**kw},201)
    def club(self,tid=None,comp=None): return self.call('GET',f'/teams/{tid or self.a}/home'+(f'?competition={comp}' if comp else ''))
    def career(self,pid=None,team=None,comp=None):
        from urllib.parse import urlencode
        return self.call('GET',f'/players/{pid or self.p}/home?'+urlencode({k:v for k,v in {'team_id':team,'competition':comp}.items() if v is not None}))
    def test_profile_defaults_strict_edit_and_empty_views(self):
        h=self.club(); self.assertEqual(h['team']['colors'],[]); self.assertIsNone(h['team']['cash_cents']); self.assertIsNone(h['team']['stadium']); self.assertEqual(h['collective']['played'],0)
        self.assertEqual([p['id'] for p in h['roster']],[self.g,self.q,self.p]); self.assertEqual(self.career()['totals']['appearances'],0); self.assertIsNone(self.career()['totals']['goals_conceded'])
        path=f'/teams/{self.a}'; self.call('PATCH',path,{'colors':['#123abc','#FFFFFF'],'stadium':'Campo Central','cash_cents':123456});
        self.call('PATCH',path,{'name':'Alfa FC'}); h=self.club(); self.assertEqual(h['team']['cash_cents'],123456); self.assertEqual(h['team']['colors'],['#123ABC','#FFFFFF'])
        for bad in ({'cash_cents':True},{'cash_cents':1.25},{'colors':['red']},{'colors':['#ffffff','#FFFFFF']},{'stadium':''}): self.call('PATCH',path,bad,422)
        self.assertEqual(self.club()['team'],h['team']); self.call('PATCH',path,{'cash_cents':0}); self.assertEqual(self.club()['team']['cash_cents'],0)
        with TestClient(create_app(self.path)) as api: self.assertEqual(api.get(path).json()['stadium'],'Campo Central')
        self.call('GET','/teams/missing/home',status=404); self.call('GET','/players/missing/home',status=404)
        self.call('GET',path+'/home?competition=name:missing',status=422)
    def test_collective_filter_titles_fixtures_records_and_recalculation(self):
        r1=self.result(eid=self.e,score=(4,0),week=5,yellow_cards={'home':2,'away':0},red_cards={'home':0,'away':0})
        self.result(home=self.b,away=self.a,eid=self.e,score=(2,2),week=3,shootout_score={'home':5,'away':4})
        r3=self.result(eid=self.f,score=(0,3),week=6,wo=True,field_score={'home':1,'away':0})
        self.result(score=(1,0),week=4,competition_name='Liga')
        self.result(score=(0,1),week=7)
        self.call('POST','/honours',{'team_id':self.a,'competition_name':'Liga','season':'1870','competition_id':self.liga},201)
        self.call('POST','/honours',{'team_id':self.a,'competition_name':'Copa antiga','season':'1869'},201)
        fid=self.call('POST','/fixtures',{'edition_id':self.e,'home_team_id':self.a,'away_team_id':self.b,'week':8},201)['id']
        cancelled=self.call('POST','/fixtures',{'edition_id':self.f,'home_team_id':self.a,'away_team_id':self.b},201)['id']; self.call('PATCH','/fixtures/'+cancelled,{'status':'cancelled'})
        h=self.club(); c=h['collective']; self.assertEqual((c['played'],c['wins'],c['draws'],c['losses'],c['goals_for'],c['goals_against']),(5,2,1,2,7,6)); self.assertEqual(c['last_five'],['E','V','V','D','D']); self.assertEqual(c['biggest_wins'][0]['id'],r1['id']); self.assertEqual(c['biggest_losses'][0]['id'],r3['id']); self.assertEqual(c['yellow_cards_complete_games'],1)
        h=self.club(comp='id:'+self.liga); self.assertEqual(h['collective']['played'],2); self.assertEqual(len(h['honours']),1); self.assertEqual([f['id'] for f in h['upcoming']],[fid]); self.assertEqual(len(h['participations']),1)
        self.assertEqual(self.club(comp='name:liga')['collective']['played'],1); self.assertEqual(self.club(comp='none')['collective']['played'],1); self.assertEqual(self.club(comp='name:copa antiga')['collective']['played'],0)
        self.call('PATCH',f'/results/{r1["id"]}?confirm=true',{'official_score':{'home':0,'away':0}}); self.assertEqual(self.club(comp='id:'+self.liga)['collective']['wins'],0)
        self.call('DELETE',f'/results/{r3["id"]}?confirm=true'); self.assertEqual(self.club()['collective']['played'],4)
    def test_individual_career_transfers_filters_and_deleted_ids(self):
        p,q,g=map(self.entry,(self.p,self.q,self.g)); other=self.player('Outro','MEI',self.a); other_entry=self.entry(other)
        r=self.result(eid=self.e,score=(3,2),lineups={'home':{'starters':[p,g],'reserves':[q,other_entry]}},performance={'home':{'used':[q],'keepers':[{**g,'goals_conceded':2}]}},events=[{**p,'side':'home','type':'goal'},{**p,'side':'home','type':'goal'},{**other_entry,'side':'home','type':'yellow_card'},{'player_name':'Nome antigo','side':'home','type':'goal'},{**q,'side':'home','type':'red_card'}])
        self.assertEqual(self.career()['totals']['goals'],2); self.assertEqual(self.career()['totals']['appearances'],1); self.assertEqual(self.career()['totals']['wins'],1)
        self.assertEqual(self.career(self.q)['totals']['used_reserves'],1); self.assertEqual(self.career(other)['totals']['appearances'],0); self.assertEqual(self.career(other)['totals']['yellow_cards'],1); self.assertEqual(self.career(other)['totals']['unconfirmed_reserve_games'],1)
        self.assertEqual(self.career(self.g)['totals']['goals_conceded'],2); self.assertIsNone(self.career(self.q)['totals']['goals_conceded'])
        self.assertEqual(len([x for x in self.club()['individuals'] if x['unlinked']]),1)
        self.call('POST',f'/players/{self.p}/transfer',{'to_team_id':self.b,'reason':'Teste'}); self.call('PATCH',f'/players/{self.p}',{'name':'Nome novo'})
        self.result(home=self.b,away=self.c,eid=self.e,week=2,events=[{**p,'side':'home','type':'goal'}])
        self.result(home=self.b,away=self.c,eid=self.f,score=(1,1),week=3,lineups={'home':{'starters':[p]}},events=[{**p,'side':'home','type':'goal'},{**p,'side':'home','type':'own_goal'}])
        h=self.career(); self.assertEqual((h['totals']['goals'],h['totals']['appearances'],h['totals']['own_goals']),(4,3,1)); self.assertEqual(self.career(team=self.a,comp='id:'+self.liga)['totals']['goals'],2); self.assertEqual(self.career(team=self.b,comp='id:'+self.liga)['totals']['goals'],1); self.assertEqual(self.career(team=self.a,comp='id:'+self.cupp)['totals']['appearances'],0); self.assertEqual(len(h['by_club']),2)
        self.assertNotIn(self.p,[p['id'] for p in self.club()['roster']]); self.assertIn(self.p,[p['player_id'] for p in self.club()['individuals']])
        self.call('DELETE',f'/players/{self.p}?confirm=true'); h=self.career(); self.assertTrue(h['archived']); self.assertEqual(h['totals']['goals'],4)
        self.call('PATCH',f'/results/{r["id"]}?confirm=true',{'notes':'Mantém jogador excluído'}); self.assertEqual(self.career()['totals']['goals'],4)
    def test_performance_validation_and_backup_roundtrip(self):
        p=self.entry(self.g); valid={'home':{'keepers':[{**p,'goals_conceded':1}]}}
        r=self.result(eid=self.e,performance=valid); self.call('PATCH',f'/teams/{self.a}',{'cash_cents':-400,'stadium':'Campo','colors':['#111111']})
        before=self.call('GET','/data/export'); self.assertEqual(before['schema_version'],11)
        for perf in ({'home':{'keepers':[{**p,'goals_conceded':2}]}},{'home':{'used':[p,p]}},{'home':{'keepers':[{**p,'goals_conceded':True}]}},{'home':{'used':[p]},'away':{'used':[p]}}):
            self.call('PATCH',f'/results/{r["id"]}?confirm=true',{'performance':perf},422)
        self.assertEqual(self.call('GET','/data/export')['data'],before['data'])
        for fmt in ('json','sqlite'):
            raw=self.api.get('/data/export?format='+fmt).content
            with tempfile.TemporaryDirectory() as d, TestClient(create_app(Path(d)/'restored.db')) as dest:
                for query in ('','?preview=false','?preview=false','?mode=replace&confirm=true&preview=false'):
                    response=dest.post('/data/import'+query,content=raw); self.assertEqual(response.status_code,200,response.text)
                    if not query:self.assertEqual(dest.get('/teams').json(),[])
                    else:self.assertEqual(dest.get('/data/export').json()['data'],before['data'])
                self.assertEqual(dest.get(f'/players/{self.g}/home').json()['totals']['goals_conceded'],1)
        legacy=copy.deepcopy(before); legacy['schema_version']=9; legacy['data'].pop('coaches',None)
        for t in legacy['data']['teams']:
            for k in ('colors','stadium','cash_cents'):t.pop(k)
        for r in legacy['data']['results']:r.pop('performance')
        response=self.api.post('/data/import?preview=false',json=legacy); self.assertEqual(response.status_code,200,response.text); self.assertEqual(self.call('GET','/data/export')['data'],before['data'])
        with tempfile.TemporaryDirectory() as d, TestClient(create_app(Path(d)/'legacy.db')) as dest:
            self.assertEqual(dest.post('/data/import?preview=false',json=legacy).status_code,200); self.assertIsNone(dest.get(f'/teams/{self.a}').json()['cash_cents']); self.assertIsNone(dest.get(f'/players/{self.g}/home').json()['totals']['goals_conceded'])
    def test_wo_no_field_and_conflicting_legacy_reference(self):
        p=self.entry(self.p)
        self.result(score=(3,0),wo=True,lineups={'home':{'starters':[p]}}); self.assertEqual(self.career()['totals']['appearances'],0)
        r=self.result(score=(0,0),events=[{**p,'side':'home','type':'yellow_card'},{**p,'side':'away','type':'yellow_card'}]); h=self.career(); self.assertEqual(h['conflicting_result_ids'],[r['id']]); self.assertEqual(h['totals']['yellow_cards'],0)

class ProfileMotorTests(unittest.TestCase):
    # Reuse the reference API setup, not the integration test cases themselves.
    setUp=integration.IntegrationTests.setUp; tearDown=integration.IntegrationTests.tearDown
    call=integration.IntegrationTests.call; seed=integration.IntegrationTests.seed; start=integration.IntegrationTests.start
    state=integration.IntegrationTests.state; cmd=integration.IntegrationTests.cmd; step=integration.IntegrationTests.step; choose=integration.IntegrationTests.choose
    extra_step=integration.IntegrationTests.extra_step; extra_until=integration.IntegrationTests.extra_until; draft=integration.IntegrationTests.draft
    finish=integration.IntegrationTests.finish; setup_fixture=integration.IntegrationTests.setup_fixture; fixture=integration.IntegrationTests.fixture; result=integration.IntegrationTests.result
    def test_motor_substitution_keeper_snapshot_survives_deletion(self):
        self.seed(n=8); fid=self.setup_fixture(); m=self.start(self.draft(fid)); sub=self.ids['away'][-1]; keeper=self.ids['away'][0]
        m=self.cmd(m,'away','substitute',{'out':keeper,'in':sub})
        m=self.extra_until(m,lambda x:x['phase']=='shoot'); m=self.cmd(m,m['turn'],'shoot',{'use':True})
        m=self.finish(m); r=self.result(m['id']); self.assertTrue(r['performance'])
        self.assertIn(sub,[p['player_id'] for p in r['performance']['away']['used']]); self.assertIn(sub,[p['player_id'] for p in r['performance']['away']['keepers']]); self.assertIn(keeper,[p['player_id'] for p in r['performance']['away']['keepers']])
        for side,other in (('home','away'),('away','home')): self.assertEqual(sum(p['goals_conceded'] for p in r['performance'][side]['keepers']),r['field_score'][other])
        h=self.call('GET',f'/players/{sub}/home'); self.assertEqual(h['totals']['appearances'],1); self.assertEqual(h['totals']['used_reserves'],1); self.assertEqual(h['totals']['keeper_games'],1)
        self.call('DELETE',f'/matches/{m["id"]}?version={m["version"]}'); self.assertEqual(self.call('GET',f'/players/{sub}/home'),h)
