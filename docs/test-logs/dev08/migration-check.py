"""Run with PYTHONPATH=<dev07>/tests:<dev07> build, then <dev08> check.
Only synthetic test data. This script never uses a user's campaign database.
"""
import sys,json,shutil
from pathlib import Path
from fastapi.testclient import TestClient
from tiki.api import create_app
ROOT=Path(sys.argv[2])
ROOT.mkdir(parents=True,exist_ok=True)
if sys.argv[1]=='build':
    from test_match_integration import IntegrationTests
    t=IntegrationTests(); t.setUp()
    try:
        t.seed(n=8); fid=t.setup_fixture(); eid=t.eid
        m=t.start(t.draft(fid)); sub=t.ids['away'][-1]; keeper=t.ids['away'][0]
        m=t.cmd(m,'away','substitute',{'out':keeper,'in':sub})
        m=t.extra_until(m,lambda x:x['phase']=='shoot'); m=t.cmd(m,m['turn'],'shoot',{'use':True}); m=t.finish(m); r=t.result(m['id'])
        t.call('POST',f'/editions/{eid}/close',{'team_id':t.teams['home'],'confirm':True,'notes':'Homologação sintética'})
        manual=t.call('POST','/results',{'home_team_id':t.teams['home'],'away_team_id':t.teams['away'],'competition_name':'Histórico','season':'1870','week':5,'official_score':{'home':2,'away':1}},201)
        t.call('POST','/honours',{'team_id':t.teams['home'],'competition_name':'Histórico','season':'1870'},201)
        cid=t.call('GET',f'/editions/{eid}')['competition_id']; next_e=t.call('POST','/editions',{'competition_id':cid,'season':'1873'},201)['id']; t.call('PUT',f'/editions/{next_e}/participants',{'team_ids':list(t.teams.values())}); t.eid=next_e
        active=t.start(t.draft(t.fixture())); meta={'teams':t.teams,'sub':sub,'keeper':keeper,'closed':eid,'result':r['id'],'manual':manual['id'],'active':active['id'],'active_view':t.state(active,'away'),'comp':cid}
        data=t.c.get('/data/export').json(); assert data['schema_version']==9; assert all('performance' not in r for r in data['data']['results']); assert all('cash_cents' not in a for a in data['data']['teams'])
        (ROOT/'legacy.json').write_text(json.dumps(data,ensure_ascii=False)); (ROOT/'legacy.sqlite3').write_bytes(t.c.get('/data/export?format=sqlite').content); (ROOT/'meta.json').write_text(json.dumps(meta))
        print('dev.07 real: schema=9; result manual, motor finished with substituted keeper, closed edition, manual title, active linked match.')
    finally: t.tearDown()
else:
    legacy=json.loads((ROOT/'legacy.json').read_text()); meta=json.loads((ROOT/'meta.json').read_text()); original=legacy['data']
    def normalized(d):
        d=json.loads(json.dumps(d))
        for t in d['teams']:
            for k in ('colors','stadium','cash_cents'):t.pop(k,None)
        for r in d['results']:r.pop('performance',None)
        return d
    def check(c):
        data=c.get('/data/export').json(); assert data['schema_version']==10; assert normalized(data['data'])==original
        for t in data['data']['teams']:assert t['colors']==[] and t['stadium'] is None and t['cash_cents'] is None
        by_id={r['id']:r for r in data['data']['results']}; perf=by_id[meta['result']]['performance']; assert perf is not None and by_id[meta['manual']]['performance'] is None
        assert meta['sub'] in [p['player_id'] for p in perf['away']['used']]; assert meta['sub'] in [p['player_id'] for p in perf['away']['keepers']]
        for side,other in (('home','away'),('away','home')):assert sum(p['goals_conceded'] for p in perf[side]['keepers'])==by_id[meta['result']]['field_score'][other]
        assert c.get('/matches/'+meta['active']+'?side=away').json()==meta['active_view']; h=c.get('/players/'+meta['sub']+'/home').json(); assert h['totals']['appearances']==1 and h['totals']['used_reserves']==1
        assert c.get('/teams/'+meta['teams']['home']+'/home').json()['collective']['played']==2
        assert c.patch('/results/'+meta['result']+'?confirm=true',json={'notes':'Alteração bloqueada'}).status_code==409
        return data['data']
    for mode in ('direct','json','sqlite'):
        target=ROOT/(mode+'.db')
        if target.exists(): target.unlink()
        if mode=='direct':shutil.copy2(ROOT/'legacy.sqlite3',target)
        with TestClient(create_app(target)) as c:
            if mode!='direct':
                raw=(ROOT/('legacy.json' if mode=='json' else 'legacy.sqlite3')).read_bytes()
                before=c.get('/data/export').json()['data']; p=c.post('/data/import',content=raw); assert p.status_code==200,p.text; assert c.get('/data/export').json()['data']==before
                r=c.post('/data/import?preview=false',content=raw); assert r.status_code==200,r.text
                snapshot=check(c)
                again=c.post('/data/import?preview=false',content=raw); assert again.status_code==200,again.text; assert sum(again.json()['inserted'].values())==0; assert c.get('/data/export').json()['data']==snapshot
            saved=check(c)
        with TestClient(create_app(target)) as c:
            assert check(c)==saved
            active=c.get('/matches/'+meta['active']+'?side=away').json(); assert active['status']=='playing' and active['phase']=='choose_player'
            player=active['sides']['away']['hand'][0]; rr=c.post('/matches/'+meta['active']+'/commands',json={'version':active['version'],'side':'away','action':'choose_player','data':{'player':player}}); assert rr.status_code==200,rr.text; assert rr.json()['version']==active['version']+1
        print(mode+': original rows preserved, enrichment and closed-edition protection, restart idempotent, real active command successful'+(', preview and repeated legacy merge passed' if mode!='direct' else ''))
