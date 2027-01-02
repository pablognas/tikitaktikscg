"""dev.11: administrative metadata, coach CRUD, ordering and data portability."""
import copy, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app

class ManagementTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'db.sqlite3'; self.api=TestClient(create_app(self.path))
        self.a=self.call('POST','/teams',{'name':'Alfa','country':'Teste'},201)['id']
        self.b=self.call('POST','/teams',{'name':'Beta','country':'Teste'},201)['id']
    def tearDown(self):self.api.close();self.tmp.cleanup()
    def call(self,method,url,body=None,status=200):
        r=self.api.request(method,url,**({'json':body} if body is not None else {}));self.assertEqual(r.status_code,status,r.text);return r.json()
    def player(self,name='Jogador',position='DEF',**kw):
        return self.call('POST','/players',{'name':name,'position':position,'team_id':self.a,'defense':50,'ctrl':60,'atk':70,**kw},201)
    def coach(self,**kw):
        return self.call('POST','/coaches',{'name':'Treinador','nationality':'Englaland','favorite_formation':'4-4-2','morale':-2,'team_id':self.a,**kw},201)
    def test_referee_and_contract_validation(self):
        r=self.call('POST','/referees',{'name':'Árbitro','red':1,'yellow':3,'foul':5},201);self.assertIsNone(r['nationality'])
        self.assertEqual(self.call('PATCH','/referees/'+r['id'],{'nationality':'Englaland'})['nationality'],'Englaland')
        self.call('PATCH','/referees/'+r['id'],{'nationality':' '},422)
        p=self.player();url='/players/'+p['id']; self.assertIsNone(p['contract_until'])
        for value in (-1,0,10000,1.5,True,'1872'):self.call('PATCH',url,{'contract_until':value},422)
        self.assertEqual(self.call('PATCH',url,{'contract_until':1871})['contract_until'],1871)
        self.assertEqual(self.call('PATCH',url,{'contract_until':1874})['contract_until'],1874)
        self.assertEqual(self.call('GET',url+'/home')['player']['contract_until'],1874)
        self.assertEqual(self.call('GET','/teams/'+self.a+'/home')['roster'][0]['contract_until'],1874)
        self.assertEqual(self.call('POST',url+'/transfer',{'to_team_id':self.b,'reason':'Teste','contract_until':1873})['player']['contract_until'],1873)
        self.call('POST',url+'/transfer',{'to_team_id':None,'reason':'Teste','contract_until':1873},422)
        self.assertIsNone(self.call('POST',url+'/transfer',{'to_team_id':None,'reason':'Teste'})['player']['contract_until'])
    def test_coach_crud_and_validation(self):
        c=self.coach();url='/coaches/'+c['id'];self.assertEqual(self.call('GET',url),c)
        for data in ({'morale':True},{'morale':1.5},{'morale':'2'},{'favorite_formation':''},{'nationality':' '},{'id':'new'}):self.call('PATCH',url,data,422)
        self.call('PATCH',url,{'team_id':'missing'},404);self.assertEqual(self.call('GET',url),c)
        p=self.call('PATCH',url,{'morale':14,'team_id':None,'favorite_formation':'3-5-2'});self.assertEqual(p['id'],c['id']);self.assertEqual(p['morale'],14)
        with TestClient(create_app(self.path)) as reopened:self.assertEqual(reopened.get(url).json(),p)
        self.call('DELETE',url);self.call('GET',url,status=404)
    def test_sort_modes(self):
        g=self.player('Goleiro','GOL',defense=10,ctrl=100,atk=2,ovr=None)
        d=self.player('Defensor','DEF',defense=80,ctrl=20,atk=30,ovr=0)
        a=self.player('Atacante','ATA',defense=90,ctrl=30,atk=100,ovr=200)
        z=self.player('Zagueiro','DEF',defense=85,ctrl=10,atk=10,ovr=120)
        names=lambda q:[p['id'] for p in self.call('GET','/players'+q)]
        self.assertEqual(names(''),[g['id'],d['id'],z['id'],a['id']])
        self.assertEqual(names('?sort_by=defense&group_position=false'),[a['id'],z['id'],d['id'],g['id']])
        self.assertEqual(names('?sort_by=defense'),[g['id'],z['id'],d['id'],a['id']])
        self.assertEqual(names('?sort_by=ovr&group_position=false'),[a['id'],z['id'],d['id'],g['id']])
        self.assertEqual(names('?sort_by=ctrl&group_position=false'),[g['id'],a['id'],d['id'],z['id']])
        self.assertEqual(names('?sort_by=atk&group_position=false'),[a['id'],d['id'],z['id'],g['id']])
        self.call('GET','/players?sort_by=wrong',status=422)
    def test_backups_and_legacy_merge(self):
        p=self.player(contract_until=1874); c=self.coach();r=self.call('POST','/referees',{'name':'Árbitro','nationality':'Teste','red':1,'yellow':3,'foul':5},201)
        before=self.call('GET','/data/export');self.assertEqual(before['schema_version'],12)
        self.assertEqual(self.call('GET','/data/export?scope=coaches')['data']['coaches'],[c])
        legacy=copy.deepcopy(before);legacy['schema_version']=10;legacy['data'].pop('coaches');legacy['data']['players'][0].pop('contract_until');legacy['data']['referees'][0].pop('nationality')
        self.call('POST','/data/import?preview=false',legacy);self.assertEqual(self.call('GET','/data/export')['data'],before['data'])
        for fmt in ('json','sqlite'):
            raw=self.api.get('/data/export?format='+fmt).content
            with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as dst:
                for query in ('','?preview=false','?preview=false','?preview=false&mode=replace&confirm=true'):
                    response=dst.post('/data/import'+query,content=raw);self.assertEqual(response.status_code,200,response.text)
                    self.assertEqual(dst.get('/coaches').json(),[c] if query else [])
                    if query:self.assertEqual(dst.get('/data/export').json()['data'],before['data'])
        bad=copy.deepcopy(before);bad['data']['coaches'][0]['id']='other';bad['data']['coaches'][0]['team_id']='missing';self.call('POST','/data/import?preview=false',bad,422)
        self.assertEqual(self.call('GET','/data/export')['data'],before['data'])
        with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as dst:
            response=dst.post('/data/import?preview=false',json=legacy);self.assertEqual(response.status_code,200,response.text);self.assertEqual(dst.get('/coaches').json(),[]);self.assertIsNone(dst.get('/players/'+p['id']).json()['contract_until']);self.assertIsNone(dst.get('/referees/'+r['id']).json()['nationality'])
