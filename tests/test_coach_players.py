"""dev.13: coach profile, nationality, linked zero-attribute player, backups."""
import copy, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import match_engine as game
from tiki.store import transaction, load, RuleError
import test_api

ZERO={'energy':0,'injury':0,'risk':0}
class CoachPlayerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'db.sqlite3'; self.c=TestClient(create_app(self.path)); self.teams={}; self.ids={}
        for side in ('home','away'):
            self.teams[side]=self.call('POST','/teams',{'name':side,'country':'Teste'},201)['id']
    def tearDown(self):self.c.close();self.tmp.cleanup()
    call=test_api.ApiTests.call
    state=test_api.ApiTests.state
    cmd=test_api.ApiTests.cmd
    step=test_api.ApiTests.step
    start=test_api.ApiTests.start
    draft=test_api.ApiTests.draft
    def coach(self,**kw):
        return self.call('POST','/coaches',{'name':'Técnico A','nationality':'Englaland','favorite_formation':'4-4-2','morale':3,'team_id':self.teams['home'],**kw},201)
    def enable(self,c,position='MEI'):
        return self.call('PUT','/coaches/'+c['id']+'/player',{'position':position})
    def seed_lineups(self,p):
        for side in ('home','away'):
            tid=self.teams[side]; ids=[]
            for i in range(7):
                ids.append(self.call('POST','/players',{'name':f'{side}-{i}','team_id':tid,'position':'GOL' if i==0 else 'ATA','atk':60,'ctrl':60,'defense':60,'ovr':180,'condition':ZERO,'penalty_shot':[1,1],'penalty_cover':[[1,2]]},201)['id'])
            if side=='home': ids[1]=p['id']
            self.ids[side]=ids
            self.call('PUT','/teams/'+tid+'/default-lineup',{'goalkeeper':ids[0],'outfield':ids[1:],'reserves':[]})
    def test_home_and_nationality(self):
        a=self.coach(); b=self.coach(name='Técnico B',nationality='Brasil',team_id=None);c=self.coach(name='Técnico C',nationality='ENGLALAND')
        self.assertEqual({x['id'] for x in self.call('GET','/coaches?nationality=%20englaland%20')},{a['id'],c['id']})
        self.assertEqual(self.call('GET','/coaches?nationality=Brasil'),[b])
        self.assertEqual(len(self.call('GET','/coaches?nationality=')),3)
        h=self.call('GET','/coaches/'+a['id']+'/home');self.assertEqual(h['coach'],a);self.assertIsNone(h['player']);self.assertEqual(h['career']['totals']['appearances'],0)
        self.call('PUT','/coaches/'+b['id']+'/player',{'position':'MEI'},422)
        self.call('GET','/coaches/missing/home',status=404)
    def test_identity_zero_and_lifecycle(self):
        c=self.coach();url='/coaches/'+c['id']; p=self.enable(c);pid=p['id'];pu='/players/'+pid
        self.assertEqual(pid,'coach:'+c['id']);self.assertEqual([p[k] for k in ('defense','ctrl','atk','ovr')],[0]*4)
        self.assertIsNone(p['penalty_shot']);self.assertIsNone(p['penalty_cover']);self.assertIsNone(p['condition']);self.assertEqual(self.enable(c),p)
        self.assertEqual(len(self.call('GET','/players?team_id='+self.teams['home'])),1)
        for data in ({'atk':1},{'penalty_shot':[[1,1]]},{'name':'Outro'},{'position':'GOL'},{'contract_until':1872}):self.call('PATCH',pu,data,422)
        self.call('POST',pu+'/transfer',{'to_team_id':self.teams['away'],'reason':'Teste'},422)
        self.call('DELETE',pu,status=422)
        self.call('PATCH',pu,{'condition':ZERO}); self.assertEqual(self.enable(c,'GOL')['condition'],ZERO)
        self.call('PATCH',url,{'name':'Novo nome','nationality':'Brasil','team_id':self.teams['away']});moved=self.call('GET',pu)
        self.assertEqual((moved['name'],moved['nationality'],moved['team_id'],moved['condition']),('Novo nome','Brasil',self.teams['away'],ZERO))
        self.assertEqual(self.call('GET','/teams/'+self.teams['home'])['roster'],[])
        self.call('PATCH',url,{'team_id':None});self.assertEqual(self.call('GET','/players?free=true'),[])
        self.call('PATCH',url,{'team_id':self.teams['home']});self.call('DELETE',url+'/player');self.call('GET',pu,status=404)
        self.assertEqual(self.enable(self.call('GET',url))['id'],pid)
        self.call('DELETE',url);self.call('GET',pu,status=404)
    def test_game_and_history(self):
        c=self.coach();p=self.enable(c);pid=p['id'];url='/coaches/'+c['id'];self.call('PATCH','/players/'+pid,{'condition':ZERO});self.seed_lineups(p)
        with patch.object(game.RNG,'shuffle',side_effect=lambda x:None):m=self.start(self.draft(new_flow=True))
        with transaction(self.path) as db:raw=load(db.execute('SELECT data FROM matches WHERE id=?',(m['id'],)).fetchone()[0])
        self.assertEqual(game.score(raw,pid,'ATK'),0);self.assertEqual(game.score(raw,pid,'DEF'),0)
        with self.assertRaises(RuleError):game.penalty_outcome(raw,'home',pid)
        raw['sides']['home']['goalkeeper']=pid
        with self.assertRaises(RuleError):game.penalty_outcome(raw,'away',self.ids['away'][1])
        self.call('PATCH',url,{'name':'Durante jogo'},409);self.call('DELETE',url+'/player',status=409);self.call('DELETE',url,status=409)
        self.call('PUT',url+'/player',{'position':'GOL'},409)
        # Explicitly use the coach in the first duel, rather than relying on random deck order.
        m=self.cmd(m,'away','choose_player',{'player':self.ids['away'][1]});m=self.cmd(m,'home','choose_player',{'player':pid})
        for _ in range(250):
            if m['status']!='playing':break
            m=self.step(m)
        self.assertEqual(m['status'],'finished');h=self.call('GET',url+'/home');self.assertEqual(h['career']['totals']['appearances'],1);self.assertEqual(h['career']['totals']['starts'],1)
        result=h['career']['results'][0];self.assertEqual(result['team_id'],self.teams['home'])
        self.call('DELETE',url+'/player');self.assertEqual(self.call('GET',url+'/home')['career']['totals']['appearances'],1)
        self.assertEqual(self.enable(c)['id'],pid);self.assertEqual(self.call('GET',url+'/home?team_id='+self.teams['home'])['career']['totals']['appearances'],1)
        self.call('PATCH',url,{'team_id':self.teams['away']});self.assertEqual(self.call('GET',url+'/home?team_id='+self.teams['away'])['career']['totals']['appearances'],0)
    def test_drafts_and_backups(self):
        c=self.coach();p=self.enable(c);pid=p['id'];url='/coaches/'+c['id'];self.call('PATCH','/players/'+pid,{'condition':ZERO});self.seed_lineups(p);m=self.draft(new_flow=True)
        before=self.call('GET','/data/export');self.assertEqual(before['schema_version'],12)
        for fmt in ('json','sqlite'):
            data=self.c.get('/data/export?format='+fmt).content
            with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as dst:
                for query in ('','?preview=false','?preview=false','?preview=false&mode=replace&confirm=true'):
                    r=dst.post('/data/import'+query,content=data);self.assertEqual(r.status_code,200,r.text)
                    if query:self.assertEqual(dst.get('/data/export').json()['data'],before['data'])
                self.assertEqual(dst.get(url+'/home').json()['player'],self.call('GET','/players/'+pid))
        for change in ('orphan','stats','map','team','name'):
            bad=copy.deepcopy(before);row=next(x for x in bad['data']['players'] if x['id']==pid)
            if change=='orphan':bad['data']['coaches']=[]
            elif change=='stats':row['atk']=1
            elif change=='map':row['penalty_cover']=[]
            elif change=='team':row['team_id']=self.teams['away']
            else:row['name']='Outro nome'
            with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as dst:
                r=dst.post('/data/import?preview=false',json=bad);self.assertEqual(r.status_code,422,r.text);self.assertEqual(dst.get('/players').json(),[])
        self.call('PATCH',url,{'team_id':self.teams['away']});new=self.state(m);self.assertGreater(new['version'],m['version']);self.assertIsNone(new['preparation']['home']['lineup']);self.assertIsNone(self.call('GET','/teams/'+self.teams['home'])['default_lineup'])
