"""Synthetic dev.13 -> dev.14, actual original code and active coach-player."""
import sys,json,shutil,copy
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import match_engine as game
from unittest.mock import patch
root=Path(sys.argv[2]);root.mkdir(parents=True,exist_ok=True)
if sys.argv[1]=='build':
    from test_coach_players import CoachPlayerTests,ZERO
    t=CoachPlayerTests();t.setUp()
    try:
        c=t.coach();p=t.enable(c);pid=p['id'];t.call('PATCH','/players/'+pid,{'condition':ZERO});t.seed_lineups(p)
        extra=t.call('POST','/players',{'name':'Transferência histórica','position':'DEF','defense':0,'ctrl':0,'atk':0,'team_id':t.teams['away']},201)
        t.call('POST','/players/'+extra['id']+'/transfer',{'to_team_id':t.teams['home'],'reason':'Teste'})
        with patch.object(game.RNG,'shuffle',side_effect=lambda x:None):m=t.start(t.draft(new_flow=True))
        m=t.cmd(m,'away','choose_player',{'player':t.ids['away'][1]});m=t.cmd(m,'home','choose_player',{'player':pid})
        data=t.call('GET','/data/export');assert data['schema_version']==11 and data['api_version']=='0.10.0-dev.13';assert all(p['contract_weeks'] is None for p in data['data']['players'])
        (root/'legacy.json').write_text(json.dumps(data));(root/'legacy.sqlite3').write_bytes(t.c.get('/data/export?format=sqlite').content)
        (root/'meta.json').write_text(json.dumps({'match':m['id'],'turn':m['turn'],'possession':m['possession'],'view':t.state(m,m['turn']),'coach':c['id'],'player':pid,'extra':extra['id']}))
        print('dev.13 original: contratos vazios, transferência, treinador-jogador e duelo ativo.')
    finally:t.tearDown()
else:
    legacy=json.loads((root/'legacy.json').read_text());meta=json.loads((root/'meta.json').read_text());expected=copy.deepcopy(legacy['data'])
    for table in ('players','transfers'):
        for p in expected[table]:
            if 'contract_weeks' in p:p.pop('contract_weeks');p['contract_until']=None
    def check(c):
        data=c.get('/data/export').json();assert data['schema_version']==12 and data['api_version']=='0.10.0-dev.14';assert data['data']==expected
        assert c.get('/coaches/'+meta['coach']+'/home').json()['player']['id']==meta['player'];assert c.get('/matches/'+meta['match']+'?side='+meta['turn']).json()==meta['view']
    for mode in ('direct','json','sqlite'):
        target=root/(mode+'.db')
        if target.exists():target.unlink()
        if mode=='direct':shutil.copy2(root/'legacy.sqlite3',target)
        with TestClient(create_app(target)) as c:
            if mode!='direct':
                raw=(root/('legacy.json' if mode=='json' else 'legacy.sqlite3')).read_bytes();old=c.get('/data/export').json()['data'];r=c.post('/data/import',content=raw);assert r.status_code==200,r.text;assert c.get('/data/export').json()['data']==old
                for i in range(2):
                    r=c.post('/data/import?preview=false',content=raw);assert r.status_code==200,r.text
                    if i:assert sum(r.json()['inserted'].values())==0
            check(c)
        with TestClient(create_app(target)) as c:
            check(c);m=meta['view'];r=c.post('/matches/'+meta['match']+'/commands',json={'version':m['version'],'side':meta['turn'],'action':'choose_action','data':{'action':'ATK' if meta['possession']==meta['turn'] else 'DEF'}});assert r.status_code==200,r.text;assert r.json()['version']==m['version']+1
        print(mode+': só campos de contrato substituídos; snapshots e ficha preservados; retomada de duelo OK.')
