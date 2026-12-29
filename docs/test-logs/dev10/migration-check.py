"""Run build09 with original v0.9.0-dev.12, verify with dev.10. Synthetic records only."""
import json, shutil, sys
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
root=Path(sys.argv[2]);root.mkdir(parents=True,exist_ok=True)

def req(c,method,path,body=None,status=200):
    r=c.request(method,path,**({'json':body} if body is not None else {}));assert r.status_code==status,(path,r.status_code,r.text);return r.json()
def export(c):return c.get('/data/export').json()['data']
if sys.argv[1]=='build09':
    from test_api import ApiTests
    t=ApiTests();t.setUp()
    try:
        t.seed(n=8); finished=t.extra_until(t.start(t.extra_draft(enabled=False)),lambda m:m['status']=='finished');active=t.start(t.extra_draft(enabled=False));view=t.state(active,'away')
        data=t.c.get('/data/export').json();assert data['api_version']=='0.9.0-dev.12' and data['schema_version']==1
        (root/'legacy.json').write_text(json.dumps(data));(root/'legacy.sqlite3').write_bytes(t.c.get('/data/export?format=sqlite').content)
        (root/'meta.json').write_text(json.dumps({'teams':t.teams,'finished':finished['id'],'active':active['id'],'active_view':view,'players':t.ids}));print('Base original v0.9.0-dev.12: schema 1, 2 clubes, atletas, partida concluída e partida ativa.')
    finally:t.tearDown()
else:
    legacy=json.loads((root/'legacy.json').read_text())['data'];meta=json.loads((root/'meta.json').read_text());a,b=meta['teams']['home'],meta['teams']['away'];expected=None
    for mode in ('direct','json','sqlite'):
        target=root/(mode+'.db');target.unlink(missing_ok=True)
        if mode=='direct':shutil.copy2(root/'legacy.sqlite3',target)
        with TestClient(create_app(target)) as c:
            if mode!='direct':
                raw=(root/('legacy.json' if mode=='json' else 'legacy.sqlite3')).read_bytes();before=export(c)
                assert c.post('/data/import',content=raw).status_code==200;assert export(c)==before
                r=c.post('/data/import?preview=false',content=raw);assert r.status_code==200,r.text
                r=c.post('/data/import?preview=false',content=raw);assert r.status_code==200,r.text;assert sum(r.json()['inserted'].values())==0
            data=export(c)
            assert all(not data[k] for k in ('competitions','editions','participations','competition_groups','group_moves','fixtures','honours'))
            assert len(data['results'])==1 and data['results'][0]['match_id']==meta['finished'] and data['results'][0]['edition_id'] is None
            for key in ('teams','players','referees','transfers','matches'):
                old={r['id']:r for r in legacy[key]};new={r['id']:r for r in data[key]};assert old.keys()==new.keys(),key
                for id,row in old.items():
                    for field,value in row.items():assert new[id].get(field)==value,(key,id,field,value,new[id].get(field))
            v=req(c,'GET','/matches/'+meta['active']+'?side=away');assert v['version']==meta['active_view']['version'];assert v['choices']==meta['active_view']['choices'];assert v['sides']==meta['active_view']['sides']
            if expected is None:expected=data
            else:assert data==expected
        with TestClient(create_app(target)) as c:
            assert export(c)==data
            v=req(c,'GET','/matches/'+meta['active']+'?side=away');res=req(c,'POST','/matches/'+meta['active']+'/commands',{'version':v['version'],'side':'away','action':'choose_player','data':{'player':v['sides']['away']['hand'][0]}});assert res['version']==v['version']+1
        print(mode+': dados legados preservados, resultado avulso único, sem competição inferida, reabertura idempotente e retomada por comando real.')
    # Complete integrated scenario from a genuine migrated database.
    target=root/'integrated.db';target.unlink(missing_ok=True);shutil.copy2(root/'legacy.sqlite3',target)
    with TestClient(create_app(target)) as c:
        def call(m,p,body=None,status=200):return req(c,m,p,body,status)
        cid=call('POST','/competitions',{'name':'Liga sintética'},201)['id']; e1,e2=[call('POST','/editions',{'competition_id':cid,'season':y},201)['id'] for y in ('1871','1872')]
        for e in (e1,e2):call('PUT',f'/editions/{e}/participants',{'team_ids':[a,b]})
        g1,g2=[call('POST','/competition_groups',{'edition_id':e1,'name':n},201)['id'] for n in ('G1','G2')]
        pa=next(p['id'] for p in call('GET',f'/editions/{e1}')['participants'] if p['team_id']==a);call('PUT',f'/participations/{pa}/group',{'group_id':g1})
        assert call('GET','/fixtures')==[]
        f=call('POST','/fixtures',{'edition_id':e1,'home_team_id':a,'away_team_id':b,'week':5},201)['id'];call('PUT',f'/matches/{meta["finished"]}/fixture/{f}')
        call('POST','/results',{'edition_id':e1,'home_team_id':b,'away_team_id':a,'week':8,'official_score':{'home':0,'away':2}},201)
        call('POST','/results',{'edition_id':e2,'home_team_id':a,'away_team_id':b,'week':5,'official_score':{'home':1,'away':1}},201)
        def standing():return call('GET',f'/editions/{e1}/standings')
        before=next(r for r in standing()['general']['rows'] if r['team_id']==a);call('PUT',f'/participations/{pa}/group',{'group_id':g2});after=next(r for r in standing()['general']['rows'] if r['team_id']==a)
        for k in ('points','played','wins','draws','losses','goals_for','goals_against','yellow_cards','red_cards'):assert before[k]==after[k],k
        assert after['played']==2;assert call('GET',f'/editions/{e2}/standings')['result_count']==1
        call('POST',f'/editions/{e1}/close',{'team_id':a,'confirm':True,'notes':'Homologação sintética'});assert len(call('GET','/honours'))==1
        h=call('GET',f'/teams/{a}/home'); assert h['collective']['played']==3 and len(h['honours'])==1
        hh=call('GET',f'/head-to-head/{a}/{b}');assert len(hh['results'])==3;assert hh==call('GET',f'/head-to-head/{b}/{a}')
        player=meta['players']['home'][0];p=call('GET',f'/players/{player}/home');assert p
        snapshot=export(c)
        for fmt in ('json','sqlite'):
            raw=c.get('/data/export?format='+fmt).content;dest=root/('new-'+fmt+'.db');dest.unlink(missing_ok=True)
            with TestClient(create_app(dest)) as d:
                r=d.post('/data/import?mode=replace&preview=false&confirm=true',content=raw);assert r.status_code==200,r.text;assert export(d)==snapshot
                assert req(d,'GET',f'/teams/{a}/home')==h and req(d,'GET',f'/head-to-head/{a}/{b}')==hh
        print('Cenário integrado: duas edições, mudança de grupo sem perda, resultados manuais e motor, título homologado, home, carreira, retrospecto e round-trip JSON/SQLite preservados.')
