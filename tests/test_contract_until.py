"""dev.14: year of last contracted season, no inferred week conversion."""
import copy, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki.store import transaction, dump, load

class ContractUntilTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'db'; self.api=TestClient(create_app(self.path))
        self.a=self.api.post('/teams',json={'name':'A','country':'Teste'}).json()['id']
        self.b=self.api.post('/teams',json={'name':'B','country':'Teste'}).json()['id']
        self.p=self.api.post('/players',json={'name':'Atleta','position':'DEF','atk':20,'ctrl':30,'defense':40,'team_id':self.a}).json();self.url='/players/'+self.p['id']
    def tearDown(self):self.api.close();self.tmp.cleanup()
    def snapshot(self):return self.api.get('/data/export').json()
    def test_year_crud_transfer_and_reject_old_field(self):
        self.assertIsNone(self.p['contract_until']);self.assertNotIn('contract_weeks',self.p)
        for v in (0,-1,10000,1872.0,True,'1872'):
            self.assertEqual(self.api.patch(self.url,json={'contract_until':v}).status_code,422)
        self.assertEqual(self.api.patch(self.url,json={'contract_weeks':52}).status_code,422)
        self.assertEqual(self.api.patch(self.url,json={'contract_until':1874}).json()['contract_until'],1874)
        self.assertEqual(self.api.get(self.url+'/home').json()['player']['contract_until'],1874)
        self.assertEqual(self.api.get('/teams/'+self.a+'/home').json()['roster'][0]['contract_until'],1874)
        res=self.api.post(self.url+'/transfer',json={'to_team_id':self.b,'reason':'Teste','contract_until':1875});self.assertEqual(res.status_code,200,res.text);self.assertEqual(res.json()['contract_until'],1875)
        self.assertEqual(self.snapshot()['data']['transfers'][0]['contract_until'],1875)
        self.assertEqual(self.api.post(self.url+'/transfer',json={'to_team_id':None,'reason':'Teste','contract_until':1876}).status_code,422)
        self.assertIsNone(self.api.post(self.url+'/transfer',json={'to_team_id':None,'reason':'Teste'}).json()['player']['contract_until'])
    def test_legacy_json_merge_replace_and_direct_migration(self):
        legacy=self.snapshot();legacy['schema_version']=11;legacy['data']['players'][0].pop('contract_until');legacy['data']['players'][0]['contract_weeks']=None
        self.api.patch(self.url,json={'contract_until':1876})
        r=self.api.post('/data/import?preview=false',json=legacy);self.assertEqual(r.status_code,200,r.text);self.assertEqual(self.api.get(self.url).json()['contract_until'],1876)
        for old in (None,52):
            old_data=copy.deepcopy(legacy);old_data['data']['players'][0]['contract_weeks']=old
            with TestClient(create_app(Path(self.tmp.name)/('import-'+str(old)))) as dst:
                r=dst.post('/data/import?mode=replace&confirm=true&preview=false',json=old_data);self.assertEqual(r.status_code,200,r.text);p=dst.get(self.url).json();self.assertIsNone(p['contract_until']);self.assertNotIn('contract_weeks',p)
        with transaction(self.path,True) as db:
            p=load(db.execute('SELECT data FROM players WHERE id=?',(self.p['id'],)).fetchone()[0]);p.pop('contract_until');p['contract_weeks']=None;db.execute('UPDATE players SET data=? WHERE id=?',(dump(p),self.p['id']))
        for _ in range(2):
            with TestClient(create_app(self.path)) as dst:
                p=dst.get(self.url).json();self.assertIsNone(p['contract_until']);self.assertNotIn('contract_weeks',p)
        self.assertEqual(self.snapshot()['schema_version'],12)
