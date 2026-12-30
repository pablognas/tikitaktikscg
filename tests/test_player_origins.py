"""Country filters are read-only and independent of the current club."""
import tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app

class OriginTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'db.sqlite3'; self.api=TestClient(create_app(self.path)); self.addCleanup(self.api.close)
        self.club=self.post('/teams',{'name':'Alfa','country':'Brasil'})['id']
        self.other=self.post('/teams',{'name':'Beta','country':'Inglaterra'})['id']
        self.players={}
        for name,n,c,team,ovr in [('Ambos','Brasil','Inglaterra',None,200),('Nacional','Brasil','Espanha',None,250),('Carta','França','Inglaterra',None,150),('Nenhum','França','Espanha',None,100),('Origem nula',None,'Inglaterra',None,120),('Carta nula','Brasil',None,self.club,180),('Desconhecido',None,None,self.club,0)]:
            self.players[name]=self.post('/players',dict(name=name,position='DEF',defense=50,ctrl=50,atk=50,ovr=ovr,nationality=n,printed_country=c,team_id=team))
    def post(self,url,body):
        r=self.api.post(url,json=body); self.assertEqual(r.status_code,201,r.text);return r.json()
    def names(self,**params):
        r=self.api.get('/players',params=params); self.assertEqual(r.status_code,200,r.text);return [p['name'] for p in r.json()]
    def test_intersection_union_and_unknown(self):
        for operator,expected in [('and',{'Ambos'}),('or',{'Ambos','Nacional','Carta','Origem nula','Carta nula'})]:
            self.assertEqual(set(self.names(nationality='Brasil',printed_country='Inglaterra',origin_operator=operator)),expected)
        self.assertEqual(self.names(nationality='Brasil',printed_country='Inglaterra'),['Ambos'])
        self.assertEqual(self.api.get('/players',params={'origin_operator':'xor'}).status_code,422)
    def test_single_and_inactive_filters(self):
        for operator in ('and','or'):
            self.assertEqual(set(self.names(nationality='  bRaSiL ',origin_operator=operator)),{'Ambos','Nacional','Carta nula'})
            self.assertEqual(set(self.names(printed_country='Inglaterra',nationality=' ',origin_operator=operator)),{'Ambos','Carta','Origem nula'})
            self.assertEqual(set(self.names(origin_operator=operator)),set(self.players))
            self.assertEqual(self.names(nationality='Alemanha',origin_operator=operator),[])
        self.assertEqual(set(self.names(nationality='França')),{'Carta','Nenhum'})
    def test_free_current_club_sort_and_transfer(self):
        params=dict(nationality='Brasil',printed_country='Inglaterra',origin_operator='or',sort_by='ovr',group_position=False)
        self.assertEqual(self.names(**params,free=True),['Nacional','Ambos','Carta','Origem nula'])
        self.assertEqual(self.names(**params,team_id=self.club),['Carta nula'])
        p=self.players['Ambos'];r=self.api.post('/players/'+p['id']+'/transfer',json={'to_team_id':self.other,'reason':'Teste'});self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.names(**params,team_id=self.other),['Ambos'])
        self.assertEqual(self.names(**params,free=True),['Nacional','Carta','Origem nula'])
        self.assertEqual(self.names(nationality='Brasil',printed_country='Inglaterra'),['Ambos'])
    def test_read_only_and_backup(self):
        before=self.api.get('/data/export').json();self.names(nationality='Brasil',printed_country='Inglaterra',origin_operator='or')
        self.assertEqual(self.api.get('/data/export').json()['data'],before['data']);self.assertEqual(before['schema_version'],11)
        for fmt in ('json','sqlite'):
            raw=self.api.get('/data/export',params={'format':fmt}).content
            with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db.sqlite3')) as api:
                r=api.post('/data/import?preview=false',content=raw);self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(api.get('/data/export').json()['data'],before['data'])
                self.assertEqual([p['name'] for p in api.get('/players?nationality=Brasil&printed_country=Inglaterra').json()],['Ambos'])
