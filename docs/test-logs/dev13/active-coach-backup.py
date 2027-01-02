"""Verify live trainer-player snapshots survive complete backups and actual commands."""
import tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import match_engine as game
from test_coach_players import CoachPlayerTests, ZERO

t=CoachPlayerTests();t.setUp()
try:
    c=t.coach();p=t.enable(c);pid=p['id'];t.call('PATCH','/players/'+pid,{'condition':ZERO});t.seed_lineups(p)
    with patch.object(game.RNG,'shuffle',side_effect=lambda x:None):m=t.start(t.draft(new_flow=True))
    m=t.cmd(m,'away','choose_player',{'player':t.ids['away'][1]});m=t.cmd(m,'home','choose_player',{'player':pid})
    before=t.call('GET','/data/export')['data'];expected=t.state(m,m['turn'])
    for fmt in ('json','sqlite'):
        raw=t.c.get('/data/export?format='+fmt).content
        with tempfile.TemporaryDirectory() as tmp,TestClient(create_app(Path(tmp)/'db')) as dst:
            r=dst.post('/data/import?preview=false',content=raw);assert r.status_code==200,r.text
            assert dst.get('/data/export').json()['data']==before
            assert dst.get('/matches/'+m['id']+'?side='+m['turn']).json()==expected
            assert dst.get('/coaches/'+c['id']+'/home').json()['player']['id']==pid
            r=dst.post('/matches/'+m['id']+'/commands',json={'version':m['version'],'side':m['turn'],'action':'choose_action','data':{'action':'ATK' if m['possession']==m['turn'] else 'DEF'}})
            assert r.status_code==200,r.text
            assert r.json()['version']==m['version']+1
            print(fmt+': ficha e partida ativa idênticas; comando de duelo retomado.')
finally:t.tearDown()
