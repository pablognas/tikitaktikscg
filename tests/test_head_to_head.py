"""Commit 09: canonical pair, combined filters, chronological records and official source."""
import tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
import test_match_integration as integration

class HeadToHeadTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.api=TestClient(create_app(Path(self.tmp.name)/'test.db')); self.addCleanup(self.api.close)
        self.a,self.b,self.c=[self.post('/teams',{'name':x,'country':'Teste'})['id'] for x in ('Alfa','Beta','Gama')]
        self.liga,self.cupp=[self.post('/competitions',{'name':x})['id'] for x in ('Liga','Cupp')]
        self.e,self.f,self.g=[self.post('/editions',{'competition_id':cid,'season':s})['id'] for cid,s in ((self.liga,'1871'),(self.liga,'1872'),(self.cupp,'1872'))]
        for eid in (self.e,self.f,self.g): self.assertEqual(self.api.put(f'/editions/{eid}/participants',json={'team_ids':[self.a,self.b,self.c]}).status_code,200)
    def post(self,url,body):
        r=self.api.post(url,json=body); self.assertEqual(r.status_code,201,r.text); return r.json()
    def result(self,h,a,score,**kw):
        return self.post('/results',{'home_team_id':h,'away_team_id':a,'official_score':dict(zip(('home','away'),score)),**kw})
    def get(self,a=None,b=None,status=200,**filters):
        r=self.api.get(f'/head-to-head/{a or self.a}/{b or self.b}',params=filters); self.assertEqual(r.status_code,status,r.text); return r.json()
    def row(self,h,tid=None):return next(t for t in h['teams'] if t['team_id']==(tid or self.a))
    def test_canonical_pair_and_combined_filters(self):
        r1=self.result(self.a,self.b,(2,0),edition_id=self.f,week=9)
        r2=self.result(self.b,self.a,(1,1),edition_id=self.e,week=8,shootout_score={'home':4,'away':5})
        r3=self.result(self.b,self.a,(0,3),edition_id=self.f,week=5,wo=True)
        self.result(self.a,self.b,(0,2),edition_id=self.g,week=6)
        self.result(self.a,self.b,(1,0),competition_name='Liga',season='1872',week=3)
        self.result(self.a,self.b,(0,0),date='1873-01-03')
        self.result(self.a,self.c,(9,0),edition_id=self.f,week=2)
        self.post('/fixtures',{'edition_id':self.e,'home_team_id':self.a,'away_team_id':self.b,'week':3})
        h=self.get(); self.assertEqual(h,self.get(self.b,self.a)); self.assertEqual(h['pair'],sorted([self.a,self.b])); a,b=self.row(h),self.row(h,self.b)
        self.assertEqual((a['played'],a['wins'],a['draws'],a['losses'],a['goals_for'],a['goals_against'],a['shootout_wins']),(6,3,2,1,7,3,1)); self.assertEqual((b['wins'],b['losses'],b['goals_for']), (1,3,3)); self.assertEqual(a['win_rate'],50.0); self.assertEqual(a['reference_points_rate'],61.11)
        h=self.get(competition='id:'+self.liga,season='season:1872',home_team_id=self.b); self.assertEqual([r['id'] for r in h['results']],[r3['id']]); self.assertEqual(self.row(h)['wins'],1); self.assertTrue(h['results'][0]['wo'])
        h=self.get(competition='id:'+self.liga); self.assertEqual([r['id'] for r in h['results']],[r2['id'],r3['id'],r1['id']]); self.assertEqual(self.row(h)['last_five'],['E','V','V']); self.assertEqual(self.row(h)['current_unbeaten'],3)
        self.assertEqual(self.get(competition='name:liga')['teams'][0]['played'],1); self.assertEqual(self.get(season='season:1873')['teams'][0]['played'],1)
        self.assertEqual(self.get(competition='id:'+self.cupp,season='season:1871')['teams'][0]['played'],0)
    def test_cards_records_and_unknown_chronology(self):
        r=self.result(self.a,self.b,(3,0),season='1872',week=1,yellow_cards={'home':2,'away':0},red_cards={'home':0,'away':0})
        s=self.result(self.b,self.a,(1,4),season='1872',week=2,events=[{'side':'away','type':'yellow_card','player_name':'Nome livre'}])
        self.result(self.a,self.b,(0,2),season='1872')
        a=self.row(self.get()); self.assertEqual((a['yellow_cards'],a['yellow_cards_complete_games']),(3,1)); self.assertEqual({r['id'] for r in a['biggest_wins']},{r['id'],s['id']}); self.assertEqual(a['last_five'],['V','V']); self.assertTrue(a['chronology_incomplete']); self.assertIsNone(a['current_unbeaten'])
        self.assertEqual(self.get()['results'][-1]['chronology_known'],False)
        self.assertEqual(self.get(season='season:1872')['teams'][0]['played'],3)
    def test_read_only_correction_deletion_and_empty(self):
        h=self.get(self.a,self.c); self.assertEqual(h['results'],[]); self.assertIsNone(self.row(h)['win_rate']); self.assertIsNone(self.row(h)['longest_unbeaten'])
        r=self.result(self.a,self.b,(2,0),season='1872',week=1); before=self.api.get('/data/export').json()['data']; self.get(); self.assertEqual(self.api.get('/data/export').json()['data'],before)
        body={k:v for k,v in r.items() if k not in ('id','origin','match_id')}; body['official_score']={'home':0,'away':1}; body['field_score']=None
        response=self.api.patch('/results/'+r['id']+'?confirm=true',json=body); self.assertEqual(response.status_code,200,response.text); self.assertEqual(self.row(self.get())['losses'],1)
        response=self.api.delete('/results/'+r['id']+'?confirm=true'); self.assertEqual(response.status_code,200,response.text); self.assertEqual(self.row(self.get())['played'],0)
        for fmt in ('json','sqlite'):
            raw=self.api.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/('restored-'+fmt+'.db'))) as other:
                r=other.post('/data/import?mode=replace&confirm=true&preview=false',content=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(other.get(f'/head-to-head/{self.a}/{self.b}').json(),self.get())
    def test_invalid_filters(self):
        self.get(self.a,self.a,status=422); self.get(self.a,'missing',status=404)
        self.get(status=422,home_team_id=self.c); self.get(status=422,competition='none'); self.get(status=422,season='season:1872')

class MotorHeadToHeadTests(unittest.TestCase):
    setUp=integration.IntegrationTests.setUp; tearDown=integration.IntegrationTests.tearDown
    for _name in ('call','seed','start','state','cmd','step','choose','extra_step','extra_until','setup_fixture','fixture','draft','finish','result','manual','data'):
        locals()[_name]=getattr(integration.IntegrationTests,_name)
    def test_motor_and_manual_count_once(self):
        self.seed(n=8); fid=self.setup_fixture(); m=self.start(self.draft(fid)); url='/head-to-head/'+self.teams['home']+'/'+self.teams['away']; self.assertEqual(self.call('GET',url)['results'],[])
        m=self.finish(m); result=self.result(m['id']); self.assertEqual([r['id'] for r in self.call('GET',url)['results']],[result['id']]); self.manual(self.fixture()); h=self.call('GET',url); self.assertEqual(h['teams'][0]['played'],2)
        self.call('PUT',f'/matches/{m["id"]}/fixture/{fid}'); self.assertEqual(self.call('GET',url),h)
        self.call('DELETE',f'/matches/{m["id"]}?version={m["version"]}'); self.assertEqual(self.call('GET',url),h)
