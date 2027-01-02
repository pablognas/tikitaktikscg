"""Build with dev.12, check with dev.13. Synthetic data only, no campaign DB."""
import sys,json,shutil
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
root=Path(sys.argv[2]);root.mkdir(parents=True,exist_ok=True)
if sys.argv[1]=='build':
    from test_match_integration import IntegrationTests
    t=IntegrationTests(); t.setUp()
    try:
        t.seed(n=8); fid=t.setup_fixture(); eid=t.eid
        coach=t.call('POST','/coaches',{'name':'Treinador legado','nationality':'Englaland','favorite_formation':'4-4-2','morale':3,'team_id':t.teams['home']},201)
        p=t.call('GET','/players')[0]; t.call('PATCH','/players/'+p['id'],{'nationality':'Brasil','printed_country':'Inglaterra'})
        m=t.finish(t.start(t.draft(fid))); result=t.result(m['id']); t.call('POST',f'/editions/{eid}/close',{'team_id':t.teams['home'],'confirm':True,'notes':'Homologação sintética'})
        manual=t.call('POST','/results',{'home_team_id':t.teams['away'],'away_team_id':t.teams['home'],'competition_name':'Histórico','season':'1870','week':5,'official_score':{'home':2,'away':1}},201)
        t.call('PATCH','/teams/'+t.teams['home'],{'colors':['#123456'],'stadium':'Estádio teste','cash_cents':12345})
        cid=t.call('GET',f'/editions/{eid}')['competition_id']; next_e=t.call('POST','/editions',{'competition_id':cid,'season':'1873'},201)['id']; t.call('PUT',f'/editions/{next_e}/participants',{'team_ids':list(t.teams.values())}); t.eid=next_e
        active=t.start(t.draft(t.fixture())); meta={'coach':coach,'teams':t.teams,'result':result['id'],'manual':manual['id'],'origin_player':p['id'],'active':active['id'],'active_view':t.state(active,'away'),'closed':eid,'home_profile':t.call('GET','/teams/'+t.teams['home']+'/home')}
        data=t.c.get('/data/export').json(); assert data['schema_version']==11 and data['api_version']=='0.10.0-dev.12'
        (root/'legacy.json').write_text(json.dumps(data,ensure_ascii=False)); (root/'legacy.sqlite3').write_bytes(t.c.get('/data/export?format=sqlite').content); (root/'meta.json').write_text(json.dumps(meta)); print('dev.12: esquema 11, título homologado, perfil editado, resultado manual, partida encerrada e partida ativa.')
    finally:t.tearDown()
else:
    legacy=json.loads((root/'legacy.json').read_text()); meta=json.loads((root/'meta.json').read_text()); a,b=meta['teams']['home'],meta['teams']['away']; url=f'/head-to-head/{a}/{b}'
    import copy
    expected=copy.deepcopy(legacy['data'])
    profile=copy.deepcopy(meta['home_profile'])
    def check(c):
        data=c.get('/data/export').json(); assert data['schema_version']==11 and data['api_version']=='0.10.0-dev.13'; assert data['data']==expected
        assert [p['id'] for p in c.get('/players?nationality=Brasil&printed_country=Inglaterra').json()]==[meta['origin_player']]
        assert c.get('/coaches/'+meta['coach']['id']+'/home').json()['coach']==meta['coach']; assert c.get('/coaches/'+meta['coach']['id']+'/home').json()['player'] is None; assert c.get('/teams/'+a+'/home').json()==profile; assert c.get('/matches/'+meta['active']+'?side=away').json()==meta['active_view']
        assert c.patch('/results/'+meta['result']+'?confirm=true',json={'notes':'Bloqueado'}).status_code==409
        h=c.get(url).json(); assert h==c.get(f'/head-to-head/{b}/{a}').json(); assert {r['id'] for r in h['results']}=={meta['result'],meta['manual']}; assert all(r['played']==2 for r in h['teams']); assert c.get('/data/export').json()['data']==expected; return h
    for mode in ('direct','json','sqlite'):
        target=root/(mode+'.db')
        if target.exists():target.unlink()
        if mode=='direct':shutil.copy2(root/'legacy.sqlite3',target)
        with TestClient(create_app(target)) as c:
            if mode!='direct':
                raw=(root/('legacy.json' if mode=='json' else 'legacy.sqlite3')).read_bytes(); old=c.get('/data/export').json()['data']; r=c.post('/data/import',content=raw); assert r.status_code==200,r.text; assert c.get('/data/export').json()['data']==old
                r=c.post('/data/import?preview=false',content=raw); assert r.status_code==200,r.text; r=c.post('/data/import?preview=false',content=raw); assert r.status_code==200,r.text; assert sum(r.json()['inserted'].values())==0
            h=check(c)
        with TestClient(create_app(target)) as c:
            assert check(c)==h; active=c.get('/matches/'+meta['active']+'?side=away').json(); player=active['sides']['away']['hand'][0]; r=c.post('/matches/'+meta['active']+'/commands',json={'version':active['version'],'side':'away','action':'choose_player','data':{'player':player}}); assert r.status_code==200,r.text; assert r.json()['version']==active['version']+1
        print(mode+': registros idênticos, retrospecto único, edição protegida, reabertura idempotente e retomada real de partida ativa.')
