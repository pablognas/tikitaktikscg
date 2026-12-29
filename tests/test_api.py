import tempfile, unittest, sqlite3
from contextlib import closing
from pathlib import Path
from tiki.store import transaction, dump, load
from unittest.mock import patch
from fastapi.testclient import TestClient
from tiki.api import create_app
from tiki import match_engine as game, report

ZERO={'energy':0,'injury':0,'risk':0}
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=self.tmp.name+'/test.db'; self.c=TestClient(create_app(self.path)); self.teams={}; self.ids={}
    def tearDown(self): self.c.close(); self.tmp.cleanup()
    def call(self,method,url,body=None,status=200):
        kw={} if body is None else {'json':body}; r=self.c.request(method,url,**kw); self.assertEqual(r.status_code,status,r.text); return r.json()
    def test_ovr_above_300_create_update_persist_export(self):
        player={'name':'Carta rara','position':'ATA','atk':108,'ctrl':105,'defense':101,'ovr':314}
        p=self.call('POST','/players',player,201); pid=p['id']
        self.assertEqual(p['ovr'],314)
        self.assertEqual(self.call('PATCH',f'/players/{pid}',{'ovr':325})['ovr'],325)
        for invalid in (-1, 300.5, '310', True):
            self.call('PATCH',f'/players/{pid}',{'ovr':invalid},422)
            self.call('POST','/players',{**player,'ovr':invalid},422)
        self.assertEqual(self.call('GET',f'/players/{pid}')['ovr'],325)
        self.assertEqual(self.call('GET','/data/export?scope=players')['data']['players'][0]['ovr'],325)
        backup=self.c.get('/data/export?format=sqlite'); self.assertEqual(backup.status_code,200)
        dest=Path(self.tmp.name)/'ovr_backup.sqlite3'; dest.write_bytes(backup.content)
        with TestClient(create_app(dest)) as restored:
            self.assertEqual(restored.get(f'/players/{pid}').json()['ovr'],325)
        with TestClient(create_app(self.path)) as reopened:
            self.assertEqual(reopened.get(f'/players/{pid}').json()['ovr'],325)
        self.assertIsNone(self.call('PATCH',f'/players/{pid}',{'ovr':None})['ovr'])
        self.assertEqual(self.call('PATCH',f'/players/{pid}',{'ovr':0})['ovr'],0)

    def seed(self,n=10):
        for side in ('home','away'):
            tid=self.call('POST','/teams',{'name':side,'country':'Teste'},201)['id']; self.teams[side]=tid; ids=[]
            for i in range(n+2):
                body={'name':f'{side}-{i}','team_id':tid,'position':'GOL' if i==0 else 'ATA','atk':90 if side=='home' else 60,'ctrl':70,'defense':50,'condition':ZERO,'penalty_shot':[1,1],'penalty_cover':[[1,2]]}
                ids.append(self.call('POST','/players',body,201)['id'])
            self.ids[side]=ids
            self.call('PUT',f'/teams/{tid}/default-lineup',{'goalkeeper':ids[0],'outfield':ids[1:n+1],'reserves':[ids[-1]]})
    def draft(self,new_flow=False):
        ref=self.call('POST','/referees',{'name':'Teste','red':1,'yellow':3,'foul':5},201)
        m=self.call('POST','/matches',{'home':self.teams['home'],'away':self.teams['away'],'minutes':[0,9,18,27,36,45,54,63,72,81],'referee_id':ref['id'],'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5},201)
        # Existing regression tests exercise legacy saved games; new tests below use the default flow.
        if not new_flow:
            with transaction(Path(self.path),True) as db:
                d=load(db.execute('SELECT data FROM matches WHERE id=?',(m['id'],)).fetchone()[0]); d['flow_version']=1
                db.execute('UPDATE matches SET data=? WHERE id=?',(dump(d),m['id']))
            m=self.state(m)
        return m
    def start(self,m): return self.call('POST',f'/matches/{m["id"]}/start',{'version':m['version']})
    def state(self,m,side=None): return self.call('GET',f'/matches/{m["id"]}'+(f'?side={side}' if side else ''))
    def cmd(self,m,side,action,data=None,status=200): return self.call('POST',f'/matches/{m["id"]}/commands',{'version':m['version'],'side':side,'action':action,'data':data or {}},status)
    def choose(self,m,side):
        view=self.state(m,side); action='ATK' if view['possession']==side else 'DEF'; return self.cmd(m,side,'choose',{'player':view['sides'][side]['hand'][0],'action':action})
    def step(self,m):
        side=m['turn']; phase=m['phase']; v=self.state(m,side); z=v['sides'][side]
        if phase=='choose': return self.choose(m,side)
        if phase=='choose_player': return self.cmd(m,side,'choose_player',{'player':z['hand'][0]})
        if phase=='choose_action': return self.cmd(m,side,'choose_action',{'action':'ATK' if m['possession']==side else 'DEF'})
        if phase=='discard': return self.cmd(m,side,'discard',{'discard':z['hand'][-1]})
        if phase=='renew' and m.get('flow_version')==2: return self.cmd(m,side,'draw')
        if phase=='rough': return self.cmd(m,side,'rough',{'use':False})
        if phase=='shoot': return self.cmd(m,side,'shoot',{'use':True})
        if phase=='renew': return self.cmd(m,side,'renew',{'discard':z['hand'][0]} if z['deck_count'] else {})
        if phase.startswith('reorganize'): return self.cmd(m,side,'reorganize',{'hand':z['hand']})
        self.fail(f'unexpected {phase}')
    def tied_duel(self, legacy=False):
        self.seed(); draft=self.draft(new_flow=True)
        if legacy:
            with transaction(Path(self.path),True) as db:
                d=load(db.execute('SELECT data FROM matches WHERE id=?',(draft['id'],)).fetchone()[0]); d['duel_rules_version']=1
                db.execute('UPDATE matches SET data=? WHERE id=?',(dump(d),draft['id']))
        m=self.start(draft)
        if legacy:
            # Simula um jogo iniciado antes da v0.7, sem marcador de versão.
            with transaction(Path(self.path),True) as db:
                d=load(db.execute('SELECT data FROM matches WHERE id=?',(m['id'],)).fetchone()[0]); d.pop('duel_rules_version')
                db.execute('UPDATE matches SET data=? WHERE id=?',(dump(d),m['id']))
        m=self.step(m); m=self.step(m)
        m=self.cmd(m,'away','choose_action',{'action':'CTRL'})
        return self.cmd(m,'home','choose_action',{'action':'CTRL'})

    def test_tie_keeps_possession_without_shot(self):
        m=self.tied_duel(); self.assertEqual((m['phase'],m['turn'],m['possession']),('rough','away','home'))
        self.assertEqual(m['pending']['results'],{'home':70,'away':70})
        self.cmd(m,'home','rough',{'use':True},409)
        m=self.cmd(m,'away','rough',{'use':False})
        self.assertEqual((m['phase'],m['possession']),('renew','home'))
        e=next(e for e in m['events'] if e['type']=='duel'); self.assertTrue(e['tied']); self.assertIsNone(e['winner']); self.assertEqual(e['possession'],'home')
        for side in ('home','away'):
            self.assertEqual(m['players'][m['choices'][side]['player']]['condition']['energy'],1)
        txt=self.c.get(f'/matches/{m["id"]}/export?format=txt').text; self.assertIn('Empate (70 x 70)',txt); self.assertIn('home mantém a posse',txt)
        self.assertEqual(self.call('GET',f'/matches/{m["id"]}/export?format=json')['duel_rules_version'],2)

    def test_tie_legal_rough_recovers_possession_after_restore(self):
        m=self.tied_duel(); raw=self.c.get('/data/export').content
        with TestClient(create_app(Path(self.tmp.name)/'tie-restored.db')) as dest:
            r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
            v=dest.get(f'/matches/{m["id"]}').json(); self.assertEqual((v['phase'],v['turn'],v['duel_rules_version']),('rough','away',2))
            with patch.object(game.RNG,'randint',side_effect=[6,12]):
                r=dest.post(f'/matches/{m["id"]}/commands',json={'version':v['version'],'side':'away','action':'rough','data':{'use':True}})
            self.assertEqual(r.status_code,200,r.text); m=r.json()
            self.assertEqual((m['phase'],m['possession']),('renew','away'))
            e=next(e for e in m['events'] if e['type']=='duel'); self.assertEqual(e['winner'],'away'); self.assertEqual(e['results'],{'home':70,'away':76})

    def test_tie_illegal_rough_awards_penalty(self):
        m=self.tied_duel()
        with patch.object(game.RNG,'randint',side_effect=[2,12]): m=self.cmd(m,'away','rough',{'use':True})
        self.assertEqual(m['phase'],'reorganize_penalty'); self.assertEqual(m['pending']['penalty_side'],'home'); self.assertTrue(any(e['type']=='yellow_card' for e in m['events']))

    def test_tie_after_legal_rough_keeps_original_possession(self):
        self.seed()
        for pid in self.ids['away'][1:]: self.call('PATCH',f'/players/{pid}',{'defense':96})
        m=self.start(self.draft(new_flow=True))
        for _ in range(4): m=self.step(m)
        self.assertEqual((m['phase'],m['turn']),('rough','home'))
        with patch.object(game.RNG,'randint',side_effect=[6,12]): m=self.cmd(m,'home','rough',{'use':True})
        self.assertEqual((m['phase'],m['possession']),('renew','home'))
        self.assertTrue(next(e for e in m['events'] if e['type']=='duel')['tied'])

    def test_legacy_tie_favors_defender(self):
        m=self.tied_duel(legacy=True); self.assertEqual((m['phase'],m['possession']),('renew','away'))
        self.assertEqual(next(e for e in m['events'] if e['type']=='duel')['winner'],'away')

    def test_new_flow_order_visibility_and_keeper(self):
        self.seed(); m=self.start(self.draft(new_flow=True)); self.assertEqual(m['phase'],'choose_player'); self.assertEqual(m['turn'],'away')
        self.assertEqual(m['sides']['home']['keeper_defense'],{'printed':50,'adjusted':50,'position_penalty':0})
        away=self.state(m,'away')['sides']['away']['hand'][0]; home=self.state(m,'home')['sides']['home']['hand'][0]
        self.cmd(m,'home','choose_player',{'player':home},409)
        self.cmd(m,'away','choose_action',{'action':'DEF'},409)
        m=self.cmd(m,'away','choose_player',{'player':away}); self.assertEqual(m['turn'],'home')
        self.assertEqual(self.state(m)['choices'],{'away':{'player':away}})
        self.assertEqual(self.state(m,'home')['choices']['away'],{'player':away})
        self.assertEqual(self.call('GET',f'/matches/{m["id"]}/export?format=json')['events'][-1]['type'],'active_player')
        m=self.cmd(m,'home','choose_player',{'player':home}); self.assertEqual((m['phase'],m['turn']),('choose_action','away'))
        self.assertEqual(set(self.state(m)['choices']),{'away','home'})
        m=self.cmd(m,'away','choose_action',{'action':'DEF'}); self.assertEqual(m['turn'],'home')
        self.assertNotIn('action',self.state(m,'home')['choices']['away'])
        self.assertNotIn('action',self.state(m)['choices']['away'])
        m=self.cmd(m,'home','choose_action',{'action':'ATK'}); self.assertEqual(m['choices']['away']['action'],'DEF')
        self.assertEqual(m['phase'],'rough'); self.assertEqual(m['events'][-1]['minute'],0)
        m=self.cmd(m,'away','rough',{'use':False}); m=self.cmd(m,'home','shoot',{'use':True})
        self.assertEqual(m['sides']['away']['keeper_defense']['adjusted'],48)
        self.assertEqual(m['sides']['away']['keeper_defense']['printed'],50)

    def test_new_flow_draw_then_discard_and_resume(self):
        self.seed(); m=self.start(self.draft(new_flow=True))
        for _ in range(10):
            if m['phase']=='renew': break
            m=self.step(m)
        self.assertEqual(m['phase'],'renew'); self.assertEqual(m['turn'],'away')
        z=self.state(m,'away')['sides']['away']; old=z['hand']; count=z['deck_count']
        self.cmd(m,'away','discard',{'discard':old[0]},409)
        m=self.cmd(m,'away','draw'); self.assertEqual((m['phase'],m['turn']),('discard','away'))
        z=self.state(m,'away')['sides']['away']; self.assertEqual(len(z['hand']),4); self.assertEqual(z['deck_count'],count-1)
        drawn=z['hand'][-1]; self.assertNotIn(drawn,old); self.assertNotIn('hand',self.state(m,'home')['sides']['away'])
        self.cmd(m,'away','draw',{},409)
        raw=self.c.get('/data/export').content
        with TestClient(create_app(Path(self.tmp.name)/'new-flow.db')) as dest:
            r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
            v=dest.get(f'/matches/{m["id"]}?side=away').json(); self.assertEqual(v['sides']['away']['hand'],z['hand']); self.assertEqual(v['phase'],'discard')
            r=dest.post(f'/matches/{m["id"]}/commands',json={'version':v['version'],'side':'away','action':'discard','data':{'discard':drawn}}); self.assertEqual(r.status_code,200,r.text)
        m=self.cmd(m,'away','discard',{'discard':drawn}); z=self.state(m,'away')['sides']['away']; self.assertEqual(z['hand'],old); self.assertIn(drawn,z['discard']); self.assertEqual((m['phase'],m['turn']),('renew','home'))
        for _ in range(250):
            if m['status']=='finished': break
            m=self.step(m)
        self.assertEqual(m['status'],'finished'); self.assertEqual(m['round'],10)
        self.assertEqual([e['minute'] for e in m['events'] if e['type']=='player_choices'],m['minutes'])
        self.assertEqual(len([e for e in m['events'] if e['type']=='active_player']),20)
        self.assertEqual(len([e for e in m['events'] if e['type']=='collective_wear']),6)
        self.assertEqual(len([e for e in m['events'] if e['type']=='renew']),14)

    def test_new_flow_import_partial_selection(self):
        self.seed(); m=self.start(self.draft(new_flow=True)); m=self.step(m)
        for phase in ('choose_player','choose_action'):
            if phase=='choose_action': m=self.step(m); m=self.step(m)
            self.assertEqual(m['phase'],phase)
            for fmt in ('json','sqlite'):
                raw=self.c.get('/data/export?format='+fmt).content
                with TestClient(create_app(Path(self.tmp.name)/(phase+'-'+fmt+'.db'))) as dest:
                    r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                    self.assertEqual(dest.get(f'/matches/{m["id"]}?side=home').json(),self.state(m,'home'))

    def test_full_match_persists_and_hides(self):
        self.seed(); m=self.draft(); mid=m['id']; pid=self.ids['home'][1]
        ls=m['preparation']['home']['lineup']; swapped={**ls,'outfield':ls['outfield'][1:]+ls['reserves'],'reserves':[pid]}
        m=self.call('PUT',f'/matches/{mid}/prepare/home?version=0',{'lineup':swapped,'conditions':{pid:{'energy':8,'injury':0,'risk':1}}}); m=self.start(m)
        a=self.state(m,'away'); self.assertEqual(a['sides']['away']['deck_count'],7); self.assertNotIn('deck',a['sides']['away']); self.assertNotIn('hand',a['sides']['home'])
        self.assertEqual(self.call('GET',f'/teams/{self.teams["home"]}')['default_lineup'],ls)
        self.call('POST',f'/players/{pid}/transfer',{'to_team_id':None,'reason':'teste'},409)
        m=self.choose(m,'away'); self.assertEqual(self.state(m,'home')['choices'],{})
        self.assertFalse(any(e['type']=='player_choices' for e in self.call('GET',f'/matches/{mid}/export?format=json')['events']))
        self.cmd({**m,'version':m['version']-1},'home','choose',{},409)
        for _ in range(200):
            if m['status']=='finished': break
            m=self.step(m)
        self.assertEqual(m['status'],'finished'); self.assertEqual(m['round'],10)
        audit=self.call('GET',f'/matches/{mid}/audit'); self.assertEqual(len([e for e in audit['events'] if e['type']=='duel']),10)
        self.assertEqual([e['minute'] for e in audit['events'] if e['type']=='player_choices'],audit['minutes'])
        self.assertEqual([e['minute'] for e in audit['events']],sorted(e['minute'] for e in audit['events']))
        self.assertEqual(next(e['minute'] for e in audit['events'] if e['type']=='second_half'),audit['minutes'][5])
        self.assertEqual(len([e for e in audit['events'] if e['type']=='collective_wear']),6)
        for side in ('home','away'):
            self.assertCountEqual(audit['sides'][side]['initial_deck'],audit['lineups'][side]['outfield'])
        self.assertEqual(self.call('GET',f'/players/{pid}')['condition']['risk'],1)
        new=TestClient(create_app(self.path)); self.assertEqual(new.get(f'/matches/{mid}').json()['status'],'finished'); new.close()
        transfer=self.call('POST',f'/players/{pid}/transfer',{'to_team_id':None,'reason':'teste'}); self.assertTrue(transfer['default_lineup_invalidated']); self.assertIsNone(self.call('GET',f'/teams/{self.teams["home"]}')['default_lineup'])
    def test_keeper_outfield_default_and_preparation(self):
        self.seed(n=7)
        ids=self.ids['home']; tid=self.teams['home']; keeper=ids[1]
        # Editing the printed position must not invalidate an otherwise legal lineup.
        self.call('PATCH',f'/players/{keeper}',{'position':'GOL','ovr':315})
        ls={'goalkeeper':ids[0],'outfield':ids[1:8],'reserves':[ids[-1]]}
        self.call('PUT',f'/teams/{tid}/default-lineup',ls)
        m=self.draft()
        m=self.call('PUT',f'/matches/{m["id"]}/prepare/home?version=0',{'lineup':ls,'conditions':{keeper:{'energy':2,'injury':1,'risk':0}}})
        with patch.object(game.RNG,'shuffle',side_effect=lambda x:None): m=self.start(m)
        self.assertIn(keeper,self.state(m,'home')['sides']['home']['hand'])
        self.assertEqual(m['players'][keeper]['position'],'GOL')
        self.assertEqual(m['players'][keeper]['ovr'],315)
        m=self.choose(m,'away')
        m=self.cmd(m,'home','choose',{'player':keeper,'action':'ATK'})
        event=next(e for e in m['events'] if e['type']=='player_choices')
        self.assertEqual(event['results']['home'],71) # 90 - 4 - 5 - 10
        self.assertEqual(event['position_penalties'],{'home':10,'away':0})
        m=self.cmd(m,'away','rough',{'use':False})
        m=self.cmd(m,'home','shoot',{'use':True})
        shot=next(e for e in m['events'] if e['type']=='shot')
        self.assertEqual(shot['attack'],71); self.assertEqual(shot['defense'],50)
        self.assertIn('−10 improvisação',self.c.get(f'/matches/{m["id"]}/export?format=txt').text)
        self.assertEqual(self.call('GET',f'/players/{keeper}')['atk'],90)
        self.assertEqual(self.call('GET',f'/teams/{tid}')['default_lineup'],ls)

    def test_keeper_reserve_can_enter_outfield_and_role_penalties(self):
        self.seed(n=7)
        ids=self.ids['home']; incoming=ids[-1]
        self.call('PATCH',f'/players/{incoming}',{'position':'GOL'})
        m=self.start(self.draft()); out=self.state(m,'home')['sides']['home']['hand'][0]
        m=self.cmd(m,'home','substitute',{'out':out,'in':incoming})
        z=self.state(m,'home')['sides']['home']; self.assertIn(incoming,z['hand']); self.assertIn(out,z['removed'])
        audit=self.state(m,'home')
        for action,key in [('ATK','atk'),('CTRL','ctrl'),('DEF','defense')]:
            self.assertEqual(game.score(audit,incoming,action),audit['players'][incoming][key]-10)
            self.assertEqual(game.score(audit,out,action),audit['players'][out][key])
        self.assertEqual(game.score(audit,ids[0],'DEF',role='goalkeeper'),50)
        self.assertEqual(game.score(audit,out,'DEF',role='goalkeeper'),40)

    def test_keeper_outfield_penalty_grid_unmodified(self):
        self.seed(n=7); ids=self.ids['home']; kicker=ids[1]
        self.call('PATCH',f'/players/{kicker}',{'position':'GOL','penalty_shot':[[4,6]]})
        with patch.object(game.RNG,'shuffle',side_effect=lambda x:None): m=self.start(self.draft())
        m=self.choose(m,'away'); m=self.cmd(m,'home','choose',{'player':kicker,'action':'ATK'})
        with patch.object(game.RNG,'randint',side_effect=[2,12]): m=self.cmd(m,'away','rough',{'use':True})
        for side in ('away','home'):
            m=self.cmd(m,side,'reorganize',{'hand':self.state(m,side)['sides'][side]['hand']})
        before=m['players'][kicker]['condition']
        m=self.cmd(m,'home','penalty',{'player':kicker})
        event=next(e for e in m['events'] if e['type']=='penalty')
        self.assertEqual(event['cell'],[4,6]); self.assertFalse(event['saved'])
        self.assertEqual(m['players'][kicker]['condition'],before)

    def test_penalty_and_yellow_minutes(self):
        self.seed(n=7); m=self.start(self.draft())
        with patch.object(game.RNG,'randint',side_effect=[2,12]):
            m=self.choose(m,'away'); m=self.choose(m,'home'); self.assertEqual(m['phase'],'rough'); self.assertEqual(m['turn'],'away'); m=self.cmd(m,'away','rough',{'use':True})
        self.assertEqual(m['phase'],'reorganize_penalty')
        for side in ('away','home'):
            v=self.state(m,side); m=self.cmd(m,side,'reorganize',{'hand':v['sides'][side]['hand']})
        v=self.state(m,'home'); m=self.cmd(m,'home','penalty',{'player':v['sides']['home']['hand'][0]})
        events=m['events']; award=next(e for e in events if e['type']=='penalty_awarded'); yellow=next(e for e in events if e['type']=='yellow_card'); pen=next(e for e in events if e['type']=='penalty'); self.assertEqual((award['minute'],yellow['minute'],pen['minute']),(2,3,4)); self.assertEqual(next(e['minute'] for e in events if e['type']=='rough_play'),1);  self.assertEqual(m['score']['home'],1)
    def prepare_penalty(self, targets, cover, rows=4):
        self.seed(n=7)
        for pid in self.ids['home'][1:]:
            self.call('PATCH',f'/players/{pid}',{'penalty_shot':targets,'grid_rows':rows,'grid_cols':8 if rows==6 else 6})
        self.call('PATCH',f'/players/{self.ids["away"][0]}',{'penalty_cover':cover})
        m=self.start(self.draft())
        m=self.choose(m,'away'); m=self.choose(m,'home')
        with patch.object(game.RNG,'randint',side_effect=[2,12]):
            m=self.cmd(m,'away','rough',{'use':True})
        for side in ('away','home'):
            v=self.state(m,side); m=self.cmd(m,side,'reorganize',{'hand':v['sides'][side]['hand']})
        return m,self.state(m,'home')['sides']['home']['hand'][0]
    def test_penalty_preview_private_pool_and_reorganization(self):
        m,pid=self.prepare_penalty([[1,2],[1,3],[6,8]],[[1,2]],6)
        with transaction(self.path,True) as db:
            state=load(db.execute('SELECT data FROM matches WHERE id=?',(m['id'],)).fetchone()['data'])
            state['phase']='reorganize_penalty'; state['turn']='home'
            z=state['sides']['home']; extra=z['deck'].pop(); z['discard'].append(extra)
            db.execute('UPDATE matches SET data=? WHERE id=?',(dump(state),m['id']))
        before=self.c.get('/data/export?scope=matches').json()['data']
        public=self.call('GET',f'/matches/{m["id"]}')
        self.assertEqual(public['penalty_preview']['shooters'],{})
        self.assertEqual(self.state(m,'away')['penalty_preview']['shooters'],{})
        private=self.state(m,'home'); preview=private['penalty_preview']
        self.assertEqual((preview['rows'],preview['cols']),(4,6))
        self.assertEqual(preview['keeper'],self.ids['away'][0])
        self.assertEqual(preview['coverage']['cells'],[[1,2]])
        self.assertEqual(set(preview['shooters']),set(z['hand']+[extra]))
        self.assertEqual(preview['shooters'][pid]['cells'],[[1,2],[1,2],[4,6]])
        self.assertEqual(before,self.c.get('/data/export?scope=matches').json()['data'])
        hand=z['hand'][:2]+[extra]
        m=self.cmd(m,'home','reorganize',{'hand':hand})
        self.assertEqual(m['phase'],'penalty')
        self.assertEqual(set(self.state(m,'home')['penalty_preview']['shooters']),set(hand))
        with patch.object(game.RNG,'choice',return_value=(1,3)):
            m=self.cmd(m,'home','penalty',{'player':extra})
        self.assertNotIn('penalty_preview',m)
        self.assertTrue(next(e for e in m['events'] if e['type']=='penalty')['saved'])

    def test_penalty_preview_unknown_empty_and_legacy_maps(self):
        self.assertIsNone(game.penalty_map_preview({'penalty_shot':None},'penalty_shot',6)['cells'])
        self.assertIsNone(game.penalty_map_preview({'penalty_cover':None},'penalty_cover',6)['cells'])
        self.assertEqual(game.penalty_map_preview({'penalty_cover':[]},'penalty_cover',6)['cells'],[])
        self.assertEqual(game.penalty_map_preview({'penalty_shot':[6,8],'grid_rows':6},'penalty_shot',8)['cells'],[(4,8)])
        self.assertIsNotNone(game.penalty_map_preview({'penalty_shot':[[4,6]],'grid_cols':6},'penalty_shot',8)['error'])

    def test_multiple_penalty_targets_saved(self):
        m,pid=self.prepare_penalty([[1,1],[4,6]],[[1,1]])
        before=self.state(m,'home')['players'][pid]['condition']
        with patch.object(game.RNG,'choice',return_value=(1,1)) as choice:
            m=self.cmd(m,'home','penalty',{'player':pid})
            choice.assert_called_once_with([(1,1),(4,6)])
        pen=next(e for e in m['events'] if e['type']=='penalty')
        self.assertTrue(pen['saved']); self.assertEqual(pen['selected_cell'],[1,1]); self.assertEqual(m['score']['home'],0)
        self.assertEqual(m['players'][pid]['condition'],before)
    def test_multiple_penalty_targets_goal_and_conversion(self):
        m,pid=self.prepare_penalty([[2,1],[6,8]],[[1,1]],6)
        with patch.object(game.RNG,'choice',return_value=(6,8)) as choice:
            m=self.cmd(m,'home','penalty',{'player':pid})
            choice.assert_called_once_with([(2,1),(6,8)])
        pen=next(e for e in m['events'] if e['type']=='penalty')
        self.assertFalse(pen['saved']); self.assertEqual(pen['cell'],[4,6]); self.assertEqual(pen['selected_cell'],[6,8]); self.assertEqual(m['score']['home'],1)
    def test_invalid_penalty_map(self):
        self.seed(); pid=self.ids['home'][1]
        for cells in ([],[[1,1],[1,1]],[[5,1]],[[1,7]],[[1,8]],[[1,9]]):
            self.call('PATCH',f'/players/{pid}',{'penalty_shot':cells},422)
        self.call('PATCH',f'/players/{pid}',{'penalty_shot':[[1,1],[4,6]]})
    def test_legacy_player_metadata_and_grid_rules(self):
        self.seed(); pid=self.ids['home'][1]
        with transaction(self.path,True) as db:
            p=load(db.execute('SELECT data FROM players WHERE id=?',(pid,)).fetchone()['data']); p.pop('grid_cols'); p['penalty_shot']=[[4,8]]
            db.execute('UPDATE players SET data=? WHERE id=?',(dump(p),pid))
        updated=self.call('PATCH',f'/players/{pid}',{'name':'Legado'})
        self.assertEqual(updated['grid_cols'],8); self.assertEqual(updated['penalty_shot'],[[4,8]])
        self.call('PATCH',f'/players/{pid}',{'grid_cols':6},422)
        self.call('PATCH',f'/players/{pid}',{'grid_rows':6,'grid_cols':6},422)
        self.assertEqual([game.convert_grid((1,i),4,8,6)[1] for i in range(1,9)],[1,2,2,3,4,5,5,6])
        self.assertEqual(game.convert_grid((4,8),4,8,8),(4,8))
    def test_legacy_active_match_penalty_preserves_old_grid(self):
        m,pid=self.prepare_penalty([[2,1],[6,8]],[[1,1]],6)
        with transaction(self.path,True) as db:
            s=load(db.execute('SELECT data FROM matches WHERE id=?',(m['id'],)).fetchone()['data']); s.pop('penalty_grid_cols')
            for p in s['players'].values(): p.pop('grid_cols',None)
            db.execute('UPDATE matches SET data=? WHERE id=?',(dump(s),m['id']))
        with patch.object(game.RNG,'choice',return_value=(6,8)):
            m=self.cmd(m,'home','penalty',{'player':pid})
        pen=next(e for e in m['events'] if e['type']=='penalty')
        self.assertEqual(pen['cell'],[4,8]); self.assertEqual(pen['normalized_grid_cols'],8)
    def test_mixed_maps_defense(self):
        m,pid=self.prepare_penalty([[1,2],[1,3]],[[1,2]],6)
        with patch.object(game.RNG,'choice',return_value=(1,3)):
            m=self.cmd(m,'home','penalty',{'player':pid})
        pen=next(e for e in m['events'] if e['type']=='penalty')
        self.assertTrue(pen['saved']); self.assertEqual(pen['cell'],[1,2]); self.assertEqual(pen['normalized_grid_cols'],6)
    def test_data_export_and_restore(self):
        self.seed(); m=self.start(self.draft()); m=self.choose(m,'away')
        # A exportação administrativa é completa; a súmula permanece pública.
        data=self.call('GET','/data/export')['data']; self.assertEqual(set(data),{'teams','players','referees','transfers','matches','competitions','editions','participations','competition_groups','group_moves','fixtures','results','honours','coaches'})
        self.assertEqual(len(data['teams']),2); self.assertEqual(len(data['referees']),1)
        state=data['matches'][0]; self.assertEqual(state['version'],m['version']); self.assertIn('deck',state['sides']['away']); self.assertIn('away',state['choices'])
        for scope in data:
            subset=self.call('GET',f'/data/export?scope={scope}')['data']; self.assertEqual(subset,{scope:data[scope]})
        self.assertEqual(self.c.get('/data/export?format=sqlite&scope=players').status_code,422)
        r=self.c.get('/data/export?format=sqlite'); self.assertEqual(r.status_code,200); self.assertIn('.sqlite3',r.headers['content-disposition']); self.assertTrue(r.content.startswith(b'SQLite format 3'))
        dest=Path(self.tmp.name)/'restored.sqlite3'; dest.write_bytes(r.content)
        with closing(sqlite3.connect(dest)) as db: self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        with TestClient(create_app(dest)) as restored:
            self.assertEqual(restored.get('/data/export').json()['data'],data)
            view=restored.get(f'/matches/{m["id"]}?side=away').json(); self.assertEqual(view['choices'],state['choices']); self.assertEqual(view['sides']['away']['hand'],state['sides']['away']['hand'])
        self.assertEqual(self.call('GET','/data/export')['data'],data)
    def test_import_full_json_and_sqlite_resume(self):
        self.seed(); m=self.start(self.draft()); m=self.choose(m,'away')
        expected=self.call('GET','/data/export')['data']
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            target=Path(self.tmp.name)/('import-'+fmt+'.db')
            with TestClient(create_app(target)) as dest:
                dest.post('/teams',json={'name':'Anterior','country':'Teste'})
                old=dest.get('/data/export').json()['data']
                url='/data/import?mode=replace'
                r=dest.post(url,content=raw); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(dest.get('/data/export').json()['data'],old)
                self.assertEqual(dest.post(url+'&preview=false',content=raw).status_code,409)
                r=dest.post(url+'&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(dest.get('/data/export').json()['data'],expected)
                backup=dest.get('/data/backups/'+r.json()['backup']); self.assertEqual(backup.status_code,200)
                oldpath=Path(self.tmp.name)/('old-'+fmt+'.db'); oldpath.write_bytes(backup.content)
                with TestClient(create_app(oldpath)) as restored:
                    self.assertEqual(restored.get('/data/export').json()['data'],old)
                view=dest.get(f'/matches/{m["id"]}?side=home').json()
                res=dest.post(f'/matches/{m["id"]}/commands',json={'version':view['version'],'side':'home','action':'choose','data':{'player':view['sides']['home']['hand'][0],'action':'ATK'}})
                self.assertEqual(res.status_code,200,res.text)
    def test_partial_import_idempotent_and_conflict_rollback(self):
        self.seed(); raw=self.c.get('/data/export?scope=referees').json()
        raw['data']['referees']=[{'id':'ref-a','name':'A','red':1,'yellow':2,'foul':3}]
        url='/data/import?mode=merge&preview=false'
        r=self.c.post(url,json=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(r.json()['inserted']['referees'],1)
        r=self.c.post(url,json=raw); self.assertEqual(r.status_code,200,r.text); self.assertEqual(r.json()['skipped']['referees'],1)
        raw['data']['referees'].insert(0,{'id':'new','name':'Novo','red':1,'yellow':2,'foul':3}); raw['data']['referees'][1]['name']='Conflito'
        r=self.c.post(url,json=raw); self.assertEqual(r.status_code,409,r.text)
        self.assertEqual(len(self.call('GET','/referees')),1)
        self.assertEqual(self.c.post('/data/import?mode=replace&preview=false&confirm=true',json=raw).status_code,422)
    def test_import_invalid_and_missing_refs(self):
        self.seed(); old=self.call('GET','/data/export')['data']; raw=self.c.get('/data/export?scope=players').json()
        raw['data']['players'][0]['id']='new'; raw['data']['players'][0]['team_id']='missing'
        raw['data']['players']=raw['data']['players'][:1]
        url='/data/import?preview=false'
        self.assertEqual(self.c.post(url,json=raw).status_code,422)
        self.assertEqual(self.c.post(url,content=b'invalid').status_code,422)
        self.assertEqual(self.c.post(url,json={'events':[]}).status_code,422)
        self.assertEqual(self.call('GET','/data/export')['data'],old)
    def test_import_transfer_and_finished_match(self):
        self.seed(); m=self.start(self.draft())
        for _ in range(200):
            if m['status']=='finished': break
            m=self.step(m)
        self.assertEqual(m['status'],'finished')
        self.call('POST',f'/players/{self.ids["home"][1]}/transfer',{'to_team_id':self.teams['away'],'reason':'teste'})
        raw=self.c.get('/data/export').content; expected=self.call('GET','/data/export')['data']
        with TestClient(create_app(Path(self.tmp.name)/'finished.db')) as dest:
            r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(dest.get('/data/export').json()['data'],expected)
            self.assertEqual(dest.get(f'/matches/{m["id"]}/export?format=json').json(),self.call('GET',f'/matches/{m["id"]}/export?format=json'))

    def test_export(self):
        m,pid=self.prepare_penalty([[1,1],[4,6]],[[1,1]])
        with patch.object(game.RNG,'choice',return_value=(4,6)):
            m=self.cmd(m,'home','penalty',{'player':pid})
        url=f'/matches/{m["id"]}/export'
        r=self.c.get(url+'?format=json'); self.assertEqual(r.status_code,200); self.assertIn('.json',r.headers['content-disposition'])
        data=r.json(); self.assertEqual(data['events'],m['events']); self.assertFalse(data['complete']); self.assertNotIn('sides',data); self.assertEqual(data['teams']['home']['name'],'home'); self.assertEqual(data['referee']['name'],'Teste')
        r=self.c.get(url+'?format=txt'); self.assertEqual(r.status_code,200); self.assertIn('.txt',r.headers['content-disposition']); self.assertIn('Cobrança de pênalti',r.text); self.assertIn('00\' | R01 | #002 | Escolha dos jogadores',r.text); self.assertNotIn('Revelação das cartas',r.text); self.assertIn('04\' | R01',r.text); self.assertIn('GOL',r.text); self.assertIn('registro parcial',r.text)
        self.assertEqual(self.c.get(url+'?format=pdf').status_code,422)
        for _ in range(200):
            if m['status']=='finished': break
            m=self.step(m)
        data=self.call('GET',url+'?format=json'); self.assertTrue(data['complete']); self.assertEqual(data['official_score'],m['official_score'])
        self.call('PATCH',f'/teams/{self.teams["home"]}',{'name':'Alterado'})
        self.assertEqual(self.call('GET',url+'?format=json')['teams']['home']['name'],'home')
    def test_direct_red_wo(self):
        self.seed(n=6); m=self.start(self.draft()); m=self.choose(m,'away'); m=self.choose(m,'home')
        with patch.object(game.RNG,'randint',side_effect=[1,12]): m=self.cmd(m,'away','rough',{'use':True})
        self.assertEqual(m['status'],'finished'); self.assertEqual(m['official_score'],{'home':3,'away':0}); self.assertFalse(any(e['type']=='penalty' for e in m['events']))
    def test_second_yellow_timeline(self):
        self.seed(n=8); m=self.start(self.draft())
        offender=self.state(m,'away')['sides']['away']['hand'][0]
        m=self.cmd(m,'away','choose',{'player':offender,'action':'DEF'}); m=self.choose(m,'home')
        with patch.object(game.RNG,'randint',side_effect=[2,12]):
            m=self.cmd(m,'away','rough',{'use':True})
        for side in ('away','home'):
            z=self.state(m,side)['sides'][side]; m=self.cmd(m,side,'reorganize',{'hand':z['hand']})
        m=self.cmd(m,'home','penalty',{'player':self.state(m,'home')['sides']['home']['hand'][0]})
        for side in ('away','home'):
            z=self.state(m,side)['sides'][side]; m=self.cmd(m,side,'renew',{'discard':next(p for p in z['hand'] if p!=offender)})
        for side in ('away','home'):
            z=self.state(m,side)['sides'][side]; m=self.cmd(m,side,'reorganize',{'hand':z['hand']})
        self.assertEqual(m['round'],2); self.assertEqual(m['possession'],'away')
        m=self.cmd(m,'away','choose',{'player':offender,'action':'ATK'})
        m=self.cmd(m,'home','choose',{'player':self.state(m,'home')['sides']['home']['hand'][0],'action':'CTRL'})
        self.assertEqual(m['turn'],'away')
        with patch.object(game.RNG,'randint',side_effect=[2,12]):
            m=self.cmd(m,'away','rough',{'use':True})
        if m['phase']=='replace_expulsion':
            z=self.state(m,'away')['sides']['away']; m=self.cmd(m,'away','replace_expulsion',{'player':z['discard'][0]})
        for side in ('away','home'):
            z=self.state(m,side)['sides'][side]; m=self.cmd(m,side,'reorganize',{'hand':z['hand']})
        m=self.cmd(m,'home','penalty',{'player':self.state(m,'home')['sides']['home']['hand'][0]})
        events=[(e['type'],e['minute']) for e in m['events'] if e['round']==2 and e['type'] in ('player_choices','rough_play','penalty_awarded','yellow_card','red_card','penalty','goal')]
        self.assertEqual(events,[('player_choices',9),('rough_play',10),('penalty_awarded',11),('yellow_card',12),('red_card',13),('penalty',14),('goal',14)])
    def test_legacy_report_and_pregame_filter(self):
        state={'events':[{'type':'initial_reveal','seq':1,'minute':0},{'type':'duel_reveal','seq':2,'minute':9,'choices':{}}]}
        self.assertEqual(report.sporting_events(state),[{'type':'player_choices','seq':2,'minute':9,'choices':{}}])
        self.assertEqual(state['events'][1]['type'],'duel_reveal')
    def test_referee_snapshot(self):
        self.seed(); m=self.draft(); rid=m['referee_id']
        self.call('PATCH',f'/referees/{rid}',{'red':6},422)
        r=self.call('PATCH',f'/referees/{rid}',{'name':'Novo nome','foul':7}); self.assertEqual(r['foul'],7)
        self.assertEqual(self.call('GET',f'/referees/{rid}')['name'],'Novo nome')
        self.assertEqual(len(self.call('GET','/referees')),1)
        m=self.start(m); self.assertEqual(m['referee']['foul'],5); self.assertEqual(m['referee_id'],rid)
    def test_invalid_and_transfer(self):
        self.seed(); pid=self.ids['home'][1]; t=self.teams['away']; self.call('PATCH',f'/players/{pid}',{'team_id':t},422)
        self.call('PATCH',f'/players/{pid}',{'condition':{'energy':8,'injury':0,'risk':0}},422)
        r=self.call('POST',f'/players/{pid}/transfer',{'to_team_id':t,'reason':'teste'}); self.assertEqual(r['player']['team_id'],t)
        m=self.draft(); self.call('POST',f'/matches/{m["id"]}/start',{'version':0},422)

    def test_delete_free_agent_is_permanent(self):
        p=self.call('POST','/players',{'name':'Duplicado','position':'ATA','atk':90,'ctrl':80,'defense':70,'penalty_shot':[[1,6]],'condition':ZERO},201)
        pid=p['id']; self.assertTrue(self.call('DELETE',f'/players/{pid}')['deleted'])
        self.call('GET',f'/players/{pid}',status=404)
        self.call('DELETE',f'/players/{pid}',status=404)
        self.assertEqual(self.call('GET','/players?free=true'),[])
        self.assertEqual(self.call('GET','/data/export?scope=players')['data']['players'],[])
        with transaction(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM players WHERE id=?',(pid,)).fetchone()[0],0)

    def test_delete_updates_default_and_draft_lineups(self):
        self.seed(n=7); tid=self.teams['home']; ids=self.ids['home']; m=self.draft(new_flow=True)
        ls=m['preparation']['home']['lineup']; m=self.call('PUT',f'/matches/{m["id"]}/prepare/home?version={m["version"]}',{'lineup':ls,'conditions':{ids[-1]:ZERO,ids[1]:ZERO,ids[2]:ZERO}})
        result=self.call('DELETE',f'/players/{ids[-1]}'); self.assertEqual(result['updated_drafts'],[m['id']]); self.assertFalse(result['default_lineup_invalidated'])
        d=self.state(m); self.assertEqual(d['version'],m['version']+1); self.assertEqual(d['preparation']['home']['lineup']['reserves'],[]); self.assertNotIn(ids[-1],d['preparation']['home']['conditions'])
        self.assertEqual(self.call('GET',f'/teams/{tid}')['default_lineup']['reserves'],[])
        self.call('POST',f'/matches/{m["id"]}/start',{'version':m['version']},409)
        result=self.call('DELETE',f'/players/{ids[1]}'); self.assertFalse(result['default_lineup_invalidated'])
        self.assertEqual(len(self.call('GET',f'/teams/{tid}')['default_lineup']['outfield']),6)
        d=self.state(m); self.assertEqual(d['preparation']['home']['conditions'],{ids[2]:ZERO})
        result=self.call('DELETE',f'/players/{ids[2]}'); self.assertTrue(result['default_lineup_invalidated'])
        self.assertIsNone(self.call('GET',f'/teams/{tid}')['default_lineup']); d=self.state(m)
        self.assertEqual(d['preparation']['home'],{'lineup':None,'conditions':{}})
        self.call('POST',f'/matches/{m["id"]}/start',{'version':d['version']},422)
        self.assertEqual(len(self.call('GET',f'/teams/{tid}')['roster']),6)

    def test_delete_goalkeeper_requires_new_lineup(self):
        self.seed(); m=self.draft(); pid=self.ids['home'][0]
        self.assertTrue(self.call('DELETE',f'/players/{pid}')['default_lineup_invalidated'])
        self.assertIsNone(self.state(m)['preparation']['home']['lineup'])
        self.assertIsNone(self.call('GET',f'/teams/{self.teams["home"]}')['default_lineup'])

    def test_delete_blocked_during_active_match_then_allowed_after_cancel(self):
        self.seed(); m=self.start(self.draft()); pid=self.ids['home'][1]
        before=self.call('GET','/data/export')['data']
        self.call('DELETE',f'/players/{pid}',status=409)
        self.assertEqual(self.call('GET','/data/export')['data'],before)
        m=self.call('POST',f'/matches/{m["id"]}/cancel',{'version':m['version'],'reason':'Teste'})
        before=self.call('GET',f'/matches/{m["id"]}/audit')
        self.call('DELETE',f'/players/{pid}')
        self.assertEqual(self.call('GET',f'/matches/{m["id"]}/audit'),before)
        raw=self.c.get('/data/export').content
        with TestClient(create_app(Path(self.tmp.name)/'cancelled.db')) as dest:
            r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(dest.get(f'/matches/{m["id"]}/audit').json(),before)

    def test_delete_preserves_finished_match_and_transfers_and_restores_both_formats(self):
        self.seed(); m=self.start(self.draft(new_flow=True))
        for _ in range(200):
            if m['status']=='finished': break
            m=self.step(m)
        self.assertEqual(m['status'],'finished'); pid=self.ids['home'][1]
        self.call('POST',f'/players/{pid}/transfer',{'to_team_id':None,'reason':'Teste'})
        old_transfer=self.call('GET','/transfers')[0]
        audit=self.call('GET',f'/matches/{m["id"]}/audit'); url=f'/matches/{m["id"]}/export'; txt=self.c.get(url+'?format=txt').content; js=self.c.get(url+'?format=json').json()
        self.call('DELETE',f'/players/{pid}')
        self.assertEqual(self.call('GET','/transfers'),[{**old_transfer,'player_deleted':True,'player_name':'home-1'}])
        self.assertEqual(self.call('GET',f'/matches/{m["id"]}/audit'),audit)
        self.assertEqual(self.c.get(url+'?format=txt').content,txt); self.assertEqual(self.c.get(url+'?format=json').json(),js)
        expected=self.call('GET','/data/export')['data']
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/('delete-'+fmt+'.db'))) as dest:
                r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(dest.get('/data/export').json()['data'],expected)
                self.assertEqual(dest.get(f'/players/{pid}').status_code,404)
                self.assertEqual(dest.get(url+'?format=txt').content,txt)
                self.assertEqual(dest.get(url+'?format=json').json(),js)

    def test_delete_migrates_legacy_transfer_table_without_losing_records(self):
        self.seed(); pid=self.ids['home'][1]; self.call('POST',f'/players/{pid}/transfer',{'to_team_id':None,'reason':'Legado'})
        old=self.call('GET','/transfers')
        # Recreate the exact v0.8 foreign key, then reopen through the new app.
        with transaction(self.path,True) as db:
            db.execute('CREATE TABLE transfers_old(id INTEGER PRIMARY KEY, player_id TEXT NOT NULL REFERENCES players(id), from_team TEXT REFERENCES teams(id), to_team TEXT REFERENCES teams(id), data TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
            db.execute('INSERT INTO transfers_old SELECT * FROM transfers'); db.execute('DROP TABLE transfers'); db.execute('ALTER TABLE transfers_old RENAME TO transfers')
        with TestClient(create_app(self.path)) as dest:
            self.assertEqual(dest.get('/transfers').json(),old)
            self.assertEqual(dest.delete(f'/players/{pid}').status_code,200)
            self.assertEqual(dest.get('/players/'+pid).status_code,404)
            self.assertEqual(dest.get('/transfers').json()[0]['id'],old[0]['id'])
        with transaction(self.path) as db:
            self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
            self.assertFalse(any(r['table']=='players' for r in db.execute('PRAGMA foreign_key_list(transfers)')))

    def test_import_rejects_unmarked_orphan_transfer(self):
        self.seed(); pid=self.ids['home'][1]; self.call('POST',f'/players/{pid}/transfer',{'to_team_id':None,'reason':'Teste'})
        self.call('DELETE',f'/players/{pid}'); raw=self.call('GET','/data/export')
        del raw['data']['transfers'][0]['player_deleted']
        with TestClient(create_app(Path(self.tmp.name)/'orphan.db')) as dest:
            r=dest.post('/data/import?mode=replace&preview=false&confirm=true',json=raw); self.assertEqual(r.status_code,422,r.text)
            self.assertEqual(dest.get('/players').json(),[])

    def test_delete_finished_match_preserves_other_records(self):
        self.seed(); m=self.start(self.draft(new_flow=True))
        for _ in range(200):
            if m['status']=='finished': break
            m=self.step(m)
        self.assertEqual(m['status'],'finished')
        self.assertTrue(any(p['condition']!=ZERO for p in self.call('GET','/players')))
        self.call('POST',f'/players/{self.ids["home"][-1]}/transfer',{'to_team_id':None,'reason':'Teste'})
        other=self.draft(new_flow=True)
        before=self.call('GET','/data/export')['data']; mid=m['id']; url=f'/matches/{mid}'
        self.assertEqual(self.c.get(url+'/export?format=txt').status_code,200)
        self.assertEqual(self.call('DELETE',url+f'?version={m["version"]}'),{'id':mid,'deleted':True,'previous_status':'finished'})
        before['matches']=[x for x in before['matches'] if x['id']!=mid]
        for result in before['results']:
            if result['match_id']==mid: result['match_id']=None
        self.assertEqual(self.call('GET','/data/export')['data'],before)
        self.assertEqual([x['id'] for x in self.call('GET','/matches')],[other['id']])
        for suffix in ('','/audit','/export?format=txt','/export?format=json'):
            self.assertEqual(self.c.get(url+suffix).status_code,404)
        with transaction(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM matches WHERE id=?',(mid,)).fetchone()[0],0)
            self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())

    def test_delete_match_requires_cancellation_for_draft_or_active(self):
        self.seed(); draft=self.draft(new_flow=True); m=self.start(self.draft(new_flow=True))
        before=self.call('GET','/data/export')['data']
        for x in (draft,m):
            url=f'/matches/{x["id"]}'
            self.call('DELETE',url+f'?version={x["version"]}',status=409)
        self.assertEqual(self.call('GET','/data/export')['data'],before)
        for x in (draft,m):
            url=f'/matches/{x["id"]}'
            x=self.call('POST',url+'/cancel',{'version':x['version'],'reason':'Teste de exclusão'})
            self.assertEqual(self.call('DELETE',url+f'?version={x["version"]}')['previous_status'],'cancelled')
        before['matches']=[]
        self.assertEqual(self.call('GET','/data/export')['data'],before)
        # A exclusão não deixa bloqueios administrativos nem impede iniciar nova partida.
        self.assertEqual(self.start(self.draft(new_flow=True))['status'],'playing')

    def test_delete_match_requires_current_version_and_existing_id(self):
        self.seed(); m=self.draft(); url=f'/matches/{m["id"]}'
        m=self.call('POST',url+'/cancel',{'version':m['version'],'reason':'Teste'})
        before=self.call('GET','/data/export')['data']
        self.call('DELETE',url+f'?version={m["version"]-1}',status=409)
        for suffix in ('','?version=-1','?version=abc'):
            self.call('DELETE',url+suffix,status=422)
        self.call('DELETE','/matches/nonexistent?version=0',status=404)
        self.assertEqual(self.call('GET','/data/export')['data'],before)
        self.call('DELETE',url+f'?version={m["version"]}')
        self.call('DELETE',url+f'?version={m["version"]}',status=404)

    def test_delete_match_backup_roundtrip_and_old_backup_recovery(self):
        self.seed(); m=self.start(self.draft(new_flow=True)); url=f'/matches/{m["id"]}'
        m=self.call('POST',url+'/cancel',{'version':m['version'],'reason':'Teste'})
        old_audit=self.call('GET',url+'/audit'); other=self.draft(new_flow=True)
        before={fmt:self.c.get('/data/export?format='+fmt).content for fmt in ('json','sqlite')}
        self.call('DELETE',url+f'?version={m["version"]}')
        after=self.call('GET','/data/export')['data']
        self.assertEqual([x['id'] for x in self.call('GET','/data/export?scope=matches')['data']['matches']],[other['id']])
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/('match-delete-'+fmt+'.db'))) as dest:
                r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(dest.get('/data/export').json()['data'],after)
                self.assertEqual(dest.get(url).status_code,404)
                r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=before[fmt]); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(dest.get(url+'/audit').json(),old_audit)

    def test_players_position_order_in_all_listings(self):
        team=self.call('POST','/teams',{'name':'Clube A','country':'Teste'},201)['id']
        other=self.call('POST','/teams',{'name':'Clube B','country':'Teste'},201)['id']
        players=[]
        for name,pos,tid in [('Zeca','ATA',team),('Bruno','DEF',team),('Álvaro','DEF',team),('Zeno','GOL',team),('Ana','MEI',team),('Adão','GOL',team),('Beto','GOL',other),('Carlos','DEF',None),('Abel','ATA',None)]:
            players.append(self.call('POST','/players',{'name':name,'position':pos,'team_id':tid,'atk':50,'ctrl':50,'defense':50},201))
        expected=['Adão','Beto','Zeno','Álvaro','Bruno','Carlos','Ana','Abel','Zeca']
        names=lambda rows:[p['name'] for p in rows]
        self.assertEqual(names(self.call('GET','/players')),expected)
        own=['Adão','Zeno','Álvaro','Bruno','Ana','Zeca']
        self.assertEqual(names(self.call('GET',f'/players?team_id={team}')),own)
        self.assertEqual(names(self.call('GET',f'/teams/{team}')['roster']),own)
        self.assertEqual(names(self.call('GET','/players?free=true')),['Carlos','Abel'])
        self.assertEqual(names(self.call('GET',f'/players?team_id={team}&free=true')),[])

    def test_player_order_updates_on_edit_and_transfer(self):
        self.seed(); tid=self.teams['home']; pid=self.ids['home'][-1]
        self.call('PATCH',f'/players/{pid}',{'position':'GOL','name':'Afonso'})
        self.assertEqual(self.call('GET',f'/teams/{tid}')['roster'][0]['id'],pid)
        self.call('POST',f'/players/{pid}/transfer',{'to_team_id':None,'reason':'Teste'})
        self.assertNotIn(pid,[p['id'] for p in self.call('GET',f'/teams/{tid}')['roster']])
        self.assertEqual(self.call('GET','/players?free=true')[0]['id'],pid)

    def test_order_is_read_only_and_preserves_lineup_and_match_state(self):
        self.seed(); m=self.start(self.draft(new_flow=True))
        before=self.call('GET','/data/export')['data']
        for side,tid in self.teams.items():
            self.call('GET',f'/teams/{tid}')
            self.call('GET',f'/players?team_id={tid}')
        self.call('GET','/players')
        self.assertEqual(self.call('GET','/data/export')['data'],before)
        self.assertEqual(self.state(m),m)

    def test_report_initial_lineups_from_preparation_and_preserved_after_substitution(self):
        self.seed(n=8); m=self.draft(new_flow=True)
        ids=self.ids['home']; lineup={'goalkeeper':ids[1],'outfield':[ids[0],*ids[2:8]],'reserves':[ids[-1]]}
        m=self.call('PUT',f'/matches/{m["id"]}/prepare/home?version={m["version"]}',{'lineup':lineup,'conditions':{}})
        m=self.start(m); url=f'/matches/{m["id"]}/export'
        data=self.call('GET',url+'?format=json'); ls=data['lineups']; home=ls['home']
        self.assertEqual(home['goalkeeper'],{'id':ids[1],'name':'home-1','position':'ATA'})
        self.assertEqual([p['id'] for p in home['outfield']],lineup['outfield'])
        self.assertEqual([p['id'] for p in home['reserves']],lineup['reserves'])
        self.assertEqual(ls['away']['goalkeeper']['id'],self.ids['away'][0])
        self.assertNotIn(ids[8],{p['id'] for p in [home['goalkeeper'],*home['outfield'],*home['reserves']]})
        self.assertEqual(m['initial_lineups'],ls)
        self.assertEqual(self.state(m,'away')['initial_lineups'],ls)
        self.assertEqual(self.state(m,'home')['initial_lineups'],ls)
        self.assertNotIn('deck',str(ls)); self.assertNotIn('condition',str(ls))
        text=self.c.get(url+'?format=txt').text
        self.assertLess(text.index('ESCALAÇÕES INICIAIS'),text.index('EVENTOS (ordem de registro)'))
        self.assertIn('Goleiro: home-1 (ATA)',text); self.assertIn('home-0 (GOL)',text)
        m=self.cmd(m,'home','substitute',{'out':ids[1],'in':ids[-1]})
        self.assertEqual(m['sides']['home']['goalkeeper'],ids[-1])
        self.assertEqual(m['initial_lineups'],ls)
        self.assertEqual(self.call('GET',url+'?format=json')['lineups'],ls)
        self.assertTrue(any(e['type']=='substitution' for e in m['events']))
        for _ in range(200):
            if m['status']=='finished': break
            m=self.step(m)
        self.assertEqual(m['status'],'finished')
        self.call('PATCH',f'/players/{ids[1]}',{'name':'Renamed','position':'DEF'})
        self.call('POST',f'/players/{ids[1]}/transfer',{'to_team_id':None,'reason':'Teste'})
        self.call('DELETE',f'/players/{ids[1]}')
        self.assertEqual(self.call('GET',url+'?format=json')['lineups'],ls)
        self.assertIn('Goleiro: home-1 (ATA)',self.c.get(url+'?format=txt').text)

    def test_report_lineups_before_start_and_cancelled_before_start(self):
        self.seed(); m=self.draft(new_flow=True); url=f'/matches/{m["id"]}/export'
        for status in ('draft','cancelled'):
            if status=='cancelled':
                m=self.call('POST',f'/matches/{m["id"]}/cancel',{'version':m['version'],'reason':'Teste'})
            self.assertIsNone(m['initial_lineups'])
            self.assertIsNone(self.call('GET',url+'?format=json')['lineups'])
            self.assertIn('Escalação inicial efetiva indisponível',self.c.get(url+'?format=txt').text)

    def test_report_lineups_without_reserves_and_read_only_legacy_snapshot(self):
        self.seed(n=6); m=self.draft()
        ids=self.ids['away']; lineup={'goalkeeper':ids[0],'outfield':ids[1:7],'reserves':[]}
        m=self.call('PUT',f'/matches/{m["id"]}/prepare/away?version={m["version"]}',{'lineup':lineup,'conditions':{}})
        m=self.start(m); url=f'/matches/{m["id"]}/export'
        before=self.call('GET','/data/export')['data']
        self.assertEqual(self.call('GET',url+'?format=json')['lineups']['away']['reserves'],[])
        self.assertIn('Nenhum reserva.',self.c.get(url+'?format=txt').text)
        self.assertEqual(self.call('GET','/data/export')['data'],before)
        m=self.call('POST',f'/matches/{m["id"]}/cancel',{'version':m['version'],'reason':'Teste'})
        self.assertEqual(self.call('GET',url+'?format=json')['lineups'],m['initial_lineups'])

    def kickoff_draft(self, first='random', second='opposite', **kwargs):
        ref=self.call('POST','/referees',{'name':'Sorteio','red':1,'yellow':3,'foul':5},201)
        return self.call('POST','/matches',{'home':self.teams['home'],'away':self.teams['away'],'minutes':[0,9,18,27,36,45,54,63,72,81],'referee_id':ref['id'],'first_possession':first,'second_half_possession':second,'reserve_limit':5,'sub_limit':5,**kwargs},201)

    def test_random_kickoff_once_both_outcomes_and_second_half(self):
        self.seed(n=6)
        for winner in game.SIDES:
            with patch.object(game.RNG,'choice',return_value=winner) as rng:
                m=self.kickoff_draft(); url=f'/matches/{m["id"]}'
                self.assertEqual(self.state(m)['first_possession'],'random')
                self.assertEqual(self.call('GET',url+'/export?format=json')['events'],[])
                rng.assert_not_called()
                m=self.start(m); rng.assert_called_once_with(game.SIDES)
                self.assertEqual((m['first_possession'],m['possession'],m['second_half_possession']),(winner,winner,game.other(winner)))
                event={'seq':1,'round':1,'minute':0,'type':'kickoff','possession':winner,'method':'random'}
                self.assertEqual(m['events'],[event]); self.assertEqual(self.call('GET',url+'/export?format=json')['events'],[event])
                self.assertIn('Sorteio da posse inicial: '+winner,self.c.get(url+'/export?format=txt').text)
                self.assertEqual(self.state(m)['events'],[event])
                self.call('POST',url+'/start',{'version':m['version']},409)
                with TestClient(create_app(self.path)) as reopened:
                    self.assertEqual(reopened.get(url).json()['first_possession'],winner)
                for _ in range(100):
                    if m['round']==6: break
                    m=self.step(m)
                self.assertEqual(m['round'],6); self.assertEqual(m['possession'],game.other(winner)); rng.assert_called_once_with(game.SIDES)
                self.call('POST',url+'/cancel',{'version':m['version'],'reason':'Teste'})

    def test_manual_kickoff_and_manual_second_half_override(self):
        self.seed(n=6)
        for first,second,result in [('home','away','home'),('away','home','away'),('home','opposite','home'),('random','home','home')]:
            with patch.object(game.RNG,'choice',return_value=result) as rng:
                m=self.start(self.kickoff_draft(first,second))
                self.assertEqual(m['possession'],result)
                self.assertEqual(m['second_half_possession'],game.other(result) if second=='opposite' else second)
                if first=='random': rng.assert_called_once_with(game.SIDES)
                else:
                    rng.assert_not_called(); self.assertNotIn('method',m['events'][0])
                self.call('POST',f'/matches/{m["id"]}/cancel',{'version':m['version'],'reason':'Teste'})

    def test_kickoff_import_draft_and_started_json_sqlite(self):
        self.seed(n=6); draft=self.kickoff_draft(); active=self.kickoff_draft()
        with patch.object(game.RNG,'choice',return_value='away') as rng:
            active=self.start(active); rng.assert_called_once_with(game.SIDES)
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/('kickoff-'+fmt+'.db'))) as dest, patch.object(game.RNG,'choice',return_value='home') as rng:
                r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                draft_url=f'/matches/{draft["id"]}'; active_url=f'/matches/{active["id"]}'
                self.assertEqual(dest.get(draft_url).json()['first_possession'],'random')
                self.assertEqual(dest.get(active_url).json()['events'],active['events']); rng.assert_not_called()
                r=dest.post(active_url+'/cancel',json={'version':active['version'],'reason':'Teste'}); self.assertEqual(r.status_code,200,r.text)
                r=dest.post(draft_url+'/start',json={'version':draft['version']}); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(r.json()['first_possession'],'home'); rng.assert_called_once_with(game.SIDES)

    def test_invalid_kickoff_and_failed_start_do_not_draw(self):
        self.seed(n=6)
        ref=self.call('POST','/referees',{'name':'Teste','red':1,'yellow':3,'foul':5},201)
        body={'home':self.teams['home'],'away':self.teams['away'],'minutes':[0,9,18,27,36,45,54,63,72,81],'referee_id':ref['id'],'first_possession':'random','second_half_possession':'opposite','reserve_limit':5,'sub_limit':5}
        with patch.object(game.RNG,'choice') as rng:
            self.call('POST','/matches',{**body,'first_possession':'opposite'},422)
            self.call('POST','/matches',{**body,'second_half_possession':'random'},422)
            m=self.kickoff_draft(reserve_limit=0)
            self.call('POST',f'/matches/{m["id"]}/start',{'version':m['version']},422)
            self.assertEqual(self.state(m)['first_possession'],'random'); rng.assert_not_called()
            self.call('POST',f'/matches/{m["id"]}/cancel',{'version':m['version'],'reason':'Teste'})
            raw=self.call('GET','/data/export'); self.assertEqual(self.c.post('/data/import?mode=replace',json=raw).status_code,200); rng.assert_not_called()

    def test_active_keepers_duel_wear_and_defense(self):
        self.seed(); m=self.start(self.draft(new_flow=True)); a,h=self.ids['away'][0],self.ids['home'][0]
        hands={side:self.state(m,side)['sides'][side]['hand'] for side in game.SIDES}
        m=self.cmd(m,'away','choose_player',{'player':a}); self.assertEqual(self.state(m)['choices']['away']['player'],a)
        m=self.cmd(m,'home','choose_player',{'player':h})
        raw=self.c.get('/data/export').content
        with TestClient(create_app(Path(self.tmp.name)/'active-keepers.db')) as dest:
            r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(dest.get(f'/matches/{m["id"]}').json()['choices'],m['choices'])
        m=self.cmd(m,'away','choose_action',{'action':'DEF'}); m=self.cmd(m,'home','choose_action',{'action':'ATK'})
        self.assertEqual(m['pending']['results'],{'home':80,'away':40})
        self.assertEqual(m['events'][-1]['position_penalties'],{'home':10,'away':10})
        m=self.cmd(m,'away','rough',{'use':False}); self.assertEqual(m['phase'],'shoot')
        self.assertEqual(m['sides']['away']['keeper_defense']['adjusted'],48)
        m=self.cmd(m,'home','shoot',{'use':True}); self.assertEqual(m['score']['home'],1)
        e=next(e for e in m['events'] if e['type']=='shot'); self.assertEqual((e['player'],e['keeper'],e['attack'],e['defense']),(h,a,80,48))
        self.assertEqual(m['players'][h]['condition']['energy'],1); self.assertEqual(m['players'][a]['condition']['energy'],2)
        for side in game.SIDES:
            self.assertEqual(self.state(m,side)['sides'][side]['hand'],hands[side]); self.assertEqual(m['sides'][side]['goalkeeper'],self.ids[side][0])
        m=self.cmd(m,'away','draw'); self.cmd(m,'away','discard',{'discard':a},422)

    def test_keeper_actions_follow_possession_for_both_sides(self):
        self.seed()
        for possession in game.SIDES:
            for attack_action in ('ATK','CTRL'):
                with self.subTest(possession=possession, action=attack_action):
                    draft=self.draft(new_flow=True)
                    with transaction(self.path,True) as db:
                        state=load(db.execute('SELECT data FROM matches WHERE id=?',(draft['id'],)).fetchone()[0]); state['first_possession']=possession
                        db.execute('UPDATE matches SET data=? WHERE id=?',(dump(state),draft['id']))
                    m=self.start(draft)
                    for side in game.SIDES:
                        m=self.cmd(m,side,'choose_player',{'player':self.ids[side][0]})
                    self.assertEqual(m['allowed_actions'][possession],['ATK','CTRL'])
                    self.assertEqual(m['allowed_actions'][game.other(possession)],['DEF','CTRL'])
                    for side in game.SIDES:
                        is_attacker=side==possession
                        before=self.state(m,side)
                        self.cmd(m,side,'choose_action',{'action':'DEF' if is_attacker else 'ATK'},422)
                        self.assertEqual(self.state(m,side),before)
                        valid=attack_action if is_attacker else 'CTRL'
                        expected=(90 if side=='home' else 60)-10 if valid=='ATK' else 60
                        self.assertEqual(before['active_action_scores'][side][valid],expected)
                        m=self.cmd(m,side,'choose_action',{'action':valid})
                    self.assertEqual(m['pending']['results'][possession],(90 if possession=='home' else 60)-10 if attack_action=='ATK' else 60)
                    self.assertEqual(m['choices'][possession]['action'],attack_action)
                    self.assertEqual(m['choices'][game.other(possession)]['action'],'CTRL')
                    self.call('POST',f'/matches/{m["id"]}/cancel',{'version':m['version'],'reason':'Fim do teste'})

    def test_keeper_can_take_penalty_without_joining_hand(self):
        m,_=self.prepare_penalty([[1,1]],[[1,2]]); h=self.ids['home'][0]
        public=self.state(m); self.assertNotIn('keeper_shooter',public['penalty_preview'])
        self.assertNotIn('keeper_shooter',self.state(m,'away')['penalty_preview'])
        private=self.state(m,'home'); preview=private['penalty_preview']['keeper_shooter']; self.assertEqual(preview['player'],h); self.assertEqual(preview['map']['cells'],[[1,1]])
        hand=private['sides']['home']['hand']; before=m['players'][h]['condition']
        m=self.cmd(m,'home','penalty',{'player':h}); self.assertEqual(m['score']['home'],1)
        self.assertEqual(m['players'][h]['condition'],before); self.assertEqual(self.state(m,'home')['sides']['home']['hand'],hand)
        self.assertEqual(next(e for e in m['events'] if e['type']=='penalty')['player'],h)

    def test_legacy_match_does_not_allow_active_keeper(self):
        self.seed(); m=self.start(self.draft(new_flow=True))
        with transaction(self.path,True) as db:
            s=load(db.execute('SELECT data FROM matches WHERE id=?',(m['id'],)).fetchone()['data']); s.pop('keeper_rules_version')
            db.execute('UPDATE matches SET data=? WHERE id=?',(dump(s),m['id']))
        self.cmd(m,'away','choose_player',{'player':self.ids['away'][0]},422)
        self.assertEqual(self.state(m)['choices'],{})

    def keeper_red(self,n,second_yellow=False,discard=False):
        self.seed(n=n); m=self.start(self.draft(new_flow=True)); a=self.ids['away'][0]
        if second_yellow or discard:
            with transaction(self.path,True) as db:
                s=load(db.execute('SELECT data FROM matches WHERE id=?',(m['id'],)).fetchone()['data'])
                if second_yellow: s['cards'][a]={'yellow':1,'red':False}
                if discard: s['sides']['away']['discard'].append(s['sides']['away']['deck'].pop())
                db.execute('UPDATE matches SET data=? WHERE id=?',(dump(s),m['id']))
        m=self.cmd(m,'away','choose_player',{'player':a}); m=self.step(m); m=self.cmd(m,'away','choose_action',{'action':'DEF'}); m=self.cmd(m,'home','choose_action',{'action':'ATK'})
        with patch.object(game.RNG,'randint',side_effect=[2 if second_yellow else 1,12]): return self.cmd(m,'away','rough',{'use':True})

    def test_keeper_expulsion_reassignment_and_restore(self):
        m=self.keeper_red(7,second_yellow=True,discard=True); a=self.ids['away'][0]
        self.assertEqual((m['phase'],m['turn']),('replace_keeper','away')); self.assertIsNone(m['sides']['away']['goalkeeper']); self.assertIsNone(m['sides']['away']['keeper_defense']); self.assertIn(a,m['sides']['away']['removed'])
        hand=self.state(m,'away')['sides']['away']['hand']; replacement=hand[0]; reserve=self.ids['away'][-1]
        self.cmd(m,'away','replace_keeper',{'player':reserve},422)
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/f'keeper-red-{fmt}.db')) as dest:
                r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                r=dest.post(f'/matches/{m["id"]}/commands',json={'version':m['version'],'side':'away','action':'replace_keeper','data':{'player':replacement}}); self.assertEqual(r.status_code,200,r.text); self.assertEqual(r.json()['phase'],'replace_expulsion')
        m=self.cmd(m,'away','replace_keeper',{'player':replacement}); self.assertEqual(m['sides']['away']['goalkeeper'],replacement); self.assertEqual(m['sides']['away']['keeper_defense']['position_penalty'],10)
        m=self.cmd(m,'away','replace_expulsion',{'player':m['sides']['away']['discard'][0]}); self.assertEqual(m['phase'],'reorganize_penalty'); self.assertEqual(m['sides']['away']['substitutions'],0); self.assertEqual(m['sides']['away']['reserves'],[reserve]); self.assertEqual(len(self.state(m,'away')['sides']['away']['hand']),3)
        for side in game.SIDES: m=self.cmd(m,side,'reorganize',{'hand':self.state(m,side)['sides'][side]['hand']})
        self.assertEqual(m['penalty_preview']['keeper'],replacement); m=self.cmd(m,'home','penalty',{'player':self.ids['home'][0]})
        self.assertEqual(next(e for e in m['events'] if e['type']=='penalty')['keeper'],replacement)
        self.assertEqual(m['initial_lineups']['away']['goalkeeper']['id'],a)
        self.assertIn('Recomposição do gol',self.c.get(f'/matches/{m["id"]}/export?format=txt').text)

    def test_keeper_expulsion_draws_if_no_discards(self):
        m=self.keeper_red(7); before=self.state(m,'away')['sides']['away']; replacement=before['hand'][0]
        m=self.cmd(m,'away','replace_keeper',{'player':replacement}); z=self.state(m,'away')['sides']['away']
        self.assertEqual(m['phase'],'reorganize_penalty'); self.assertEqual(z['goalkeeper'],replacement); self.assertEqual(len(z['hand']),3); self.assertEqual(z['deck_count'],before['deck_count']-1)

    def test_keeper_expulsion_wo_below_seven(self):
        m=self.keeper_red(6); self.assertEqual(m['status'],'finished'); self.assertEqual(m['official_score'],{'home':3,'away':0}); self.assertIsNone(m['sides']['away']['goalkeeper']); self.assertFalse(any(e['type']=='penalty' for e in m['events']))
        raw=self.c.get('/data/export').content
        self.assertEqual(self.c.post('/data/import?mode=replace',content=raw).status_code,200)

    def extra_draft(self, enabled=True, minutes=None, shootout=False):
        ref=self.call('POST','/referees',{'name':'Teste extra','red':1,'yellow':3,'foul':5},201)
        return self.call('POST','/matches',{'home':self.teams['home'],'away':self.teams['away'],'minutes':[0,9,18,27,36,45,54,63,72,81],'referee_id':ref['id'],'first_possession':'home','second_half_possession':'away','reserve_limit':5,'sub_limit':5,'extra_time_enabled':enabled,'extra_time_minutes':minutes,'shootout_enabled':shootout},201)

    def extra_step(self,m):
        if m['phase']=='shoot': return self.cmd(m,m['turn'],'shoot',{'use':False})
        return self.step(m)

    def extra_until(self,m,predicate):
        for _ in range(300):
            if predicate(m): return m
            self.assertEqual(m['status'],'playing')
            m=self.extra_step(m)
        self.fail('Fluxo excedeu limite de comandos')

    def test_extra_time_full_tied_game_and_backup(self):
        self.seed(n=6); draft=self.extra_draft(); self.assertEqual(draft['extra_time_minutes'],[90,98,105,113]); m=self.start(draft)
        with patch.object(game.RNG,'choice',return_value='away') as rng:
            m=self.extra_until(m,lambda m:m['round']==11); rng.assert_called_once_with(game.SIDES)
        self.assertEqual(m['regulation_score'],{'home':0,'away':0}); self.assertEqual((m['phase'],m['possession']),('reorganize_half','away'))
        self.assertEqual(len(m['minutes']),14); self.assertIsNone(m['official_score'])
        events=m['events']; self.assertEqual(sum(e['type']=='extra_time_start' for e in events),1); self.assertFalse(any(e['type']=='full_time' for e in events))
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/('extra-'+fmt+'.db'))) as dest, patch.object(game.RNG,'choice') as rng:
                r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                restored=dest.get(f'/matches/{m["id"]}?side=away').json(); self.assertEqual(restored,self.state(m,'away')); rng.assert_not_called()
        m=self.extra_until(m,lambda m:m['round']==13); self.assertEqual((m['phase'],m['possession']),('reorganize_half','home'))
        m=self.extra_until(m,lambda m:m['status']=='finished'); self.assertEqual(m['round'],14); self.assertEqual(m['official_score'],{'home':0,'away':0})
        self.assertEqual(sum(e['type']=='full_time' for e in m['events']),1)
        self.assertEqual(sum(e['type']=='collective_wear' and e['round']>10 for e in m['events']),8)
        self.assertFalse(any(e['type']=='renew' and e['round']>10 for e in m['events']))
        report=self.call('GET',f'/matches/{m["id"]}/export?format=json'); self.assertTrue(report['extra_time_played']); self.assertEqual(report['regulation_score'],{'home':0,'away':0})
        self.assertIn('Início da prorrogação',self.c.get(f'/matches/{m["id"]}/export?format=txt').text)
        raw=self.c.get('/data/export').content; self.assertEqual(self.c.post('/data/import?mode=replace',content=raw).status_code,200)

    def test_extra_time_disabled_or_regulation_winner(self):
        self.seed(n=6)
        m=self.start(self.extra_draft(False)); m=self.extra_until(m,lambda m:m['status']=='finished'); self.assertEqual(m['round'],10); self.assertFalse(any(e['type']=='extra_time_start' for e in m['events']))
        # A partida anterior pode desgastar/lesionar cartas de forma aleatória.
        # Configure condições e atributos de teste para garantir gol no primeiro chute.
        for side in ('home','away'):
            for pid in self.ids[side]:
                self.call('PATCH',f'/players/{pid}',{'condition':ZERO,**({'atk':150} if side=='home' else {'defense':10})})
        m=self.start(self.extra_draft(True));
        # Marcar um gol real no primeiro lance e recusar as finalizações posteriores.
        while m['phase']!='shoot': m=self.step(m)
        m=self.cmd(m,m['turn'],'shoot',{'use':True}); self.assertNotEqual(m['score']['home'],m['score']['away'])
        m=self.extra_until(m,lambda m:m['status']=='finished'); self.assertEqual(m['round'],10); self.assertEqual(m['regulation_score'],m['official_score']); self.assertFalse(any(e['type']=='extra_time_start' for e in m['events']))

    def test_extra_time_config_and_invalid_schedule(self):
        self.seed(n=6); draft=self.extra_draft(True,[91,99,106,114]); self.assertEqual(draft['extra_time_minutes'],[91,99,106,114])
        body={k:draft[k] for k in ('home','away','minutes','referee_id','first_possession','second_half_possession','reserve_limit','sub_limit','extra_time_enabled','extra_time_minutes')}
        for invalid in ([85,98,105,113],[90,93,105,113],[90,98,105],[90,98,105,105]):
            self.call('POST','/matches',{**body,'extra_time_minutes':invalid},422)
        self.call('POST','/matches',{**body,'extra_time_enabled':False},422)
        raw=self.c.get('/data/export').content; self.assertEqual(self.c.post('/data/import?mode=replace',content=raw).status_code,200)

    def test_extra_time_goal_does_not_end_early(self):
        self.seed(n=6)
        for pid in self.ids['home']: self.call('PATCH',f'/players/{pid}',{'atk':150})
        for pid in self.ids['away']: self.call('PATCH',f'/players/{pid}',{'defense':10})
        m=self.start(self.extra_draft())
        with patch.object(game.RNG,'choice',return_value='home'):
            m=self.extra_until(m,lambda m:m['round']==11)
        m=self.extra_until(m,lambda m:m['phase']=='shoot' and m['turn']=='home')
        before=m['score'].copy(); m=self.cmd(m,'home','shoot',{'use':True})
        self.assertEqual(m['score']['home'],before['home']+1); self.assertEqual(m['status'],'playing')
        m=self.extra_until(m,lambda m:m['status']=='finished'); self.assertEqual(m['round'],14); self.assertEqual(m['official_score']['home'],1)

    def shootout_game(self, extra=False, unequal=False, saves=False):
        self.seed(n=7 if unequal else 6)
        if unequal:
            ids=self.ids['away']; self.call('PUT',f'/teams/{self.teams["away"]}/default-lineup',{'goalkeeper':ids[0],'outfield':ids[1:7],'reserves':[ids[-1]]})
        if saves:
            for pid in self.ids['away']: self.call('PATCH',f'/players/{pid}',{'penalty_shot':[[1,2]]})
        m=self.start(self.extra_draft(extra,shootout=True))
        with patch.object(game.RNG,'choice',return_value='home'):
            m=self.extra_until(m,lambda m:m['phase'] in ('shootout','shootout_reduce'))
        return m

    def test_shootout_direct_early_win_and_reports(self):
        m=self.shootout_game(saves=True); self.assertEqual((m['round'],m['turn']), (10,'home'))
        # Consultar explicitamente o defensor: o último comando pode devolver a visão privada do cobrador.
        m=self.state(m,'away'); self.assertNotIn('shootout_available',m); self.assertEqual(m['penalty_preview']['shooters'],{})
        before={p:x['condition'] for p,x in m['players'].items()}
        keeper=self.ids['home'][0]; reserve=self.ids['home'][-1]
        self.cmd(m,'home','shootout_kick',{'player':reserve},422)
        self.cmd(m,'away','shootout_kick',{'player':self.ids['away'][0]},409)
        m=self.cmd(m,'home','shootout_kick',{'player':keeper}); self.assertEqual(m['shootout']['score'],{'home':1,'away':0})
        m=self.cmd(m,'away','shootout_kick',{'player':self.ids['away'][0]}); self.cmd(m,'home','shootout_kick',{'player':keeper},422)
        for _ in range(4):
            side=m['turn']; v=self.state(m,side); m=self.cmd(m,side,'shootout_kick',{'player':v['shootout_available'][0]})
        self.assertEqual((m['status'],m['shootout']['winner']),('finished','home')); self.assertEqual(m['shootout']['score'],{'home':3,'away':0}); self.assertEqual(m['official_score'],{'home':0,'away':0}); self.assertEqual(len(m['shootout']['kicks']),6)
        self.assertEqual(before,{p:x['condition'] for p,x in m['players'].items()}); self.assertFalse(any(e['type']=='goal' for e in m['events']))
        report=self.call('GET',f'/matches/{m["id"]}/export?format=json'); self.assertEqual(report['shootout']['winner'],'home'); self.assertIn('Vencedor nos pênaltis: home',self.c.get(f'/matches/{m["id"]}/export?format=txt').text)
        self.assertEqual(self.call('GET','/matches')[0]['shootout_score'],{'home':3,'away':0})
        raw=self.c.get('/data/export').content; self.assertEqual(self.c.post('/data/import?mode=replace',content=raw).status_code,200)

    def test_shootout_extra_equalization_and_resume(self):
        m=self.shootout_game(extra=True,unequal=True); self.assertEqual((m['round'],m['phase'],m['turn']),(14,'shootout_reduce','home'))
        self.cmd(m,'home','shootout_reduce',{'player':self.ids['home'][0]},422)
        excluded=self.ids['home'][7]; m=self.cmd(m,'home','shootout_reduce',{'player':excluded}); self.assertEqual((m['phase'],m['turn']),('shootout','home'))
        self.cmd(m,'home','shootout_kick',{'player':excluded},422)
        m=self.cmd(m,'home','shootout_kick',{'player':self.ids['home'][0]})
        for fmt in ('json','sqlite'):
            raw=self.c.get('/data/export?format='+fmt).content
            with TestClient(create_app(Path(self.tmp.name)/('shootout-'+fmt+'.db'))) as dest, patch.object(game.RNG,'choice') as rng:
                r=dest.post('/data/import?mode=replace&preview=false&confirm=true',content=raw); self.assertEqual(r.status_code,200,r.text)
                self.assertEqual(dest.get(f'/matches/{m["id"]}?side=away').json(),self.state(m,'away')); rng.assert_not_called()
        m=self.cmd(m,'away','shootout_kick',{'player':self.ids['away'][0]}); self.assertEqual(m['shootout']['score'],{'home':1,'away':1})

    def test_shootout_sudden_death_and_rotation(self):
        self.seed(n=6)
        # Each side has six goals and one save available. Both miss on kick 7.
        for side in game.SIDES: self.call('PATCH',f'/players/{self.ids[side][6]}',{'penalty_shot':[[1,2]]})
        m=self.start(self.extra_draft(False,shootout=True))
        with patch.object(game.RNG,'choice',return_value='away'):
            m=self.extra_until(m,lambda m:m['phase']=='shootout')
        for i in range(7):
            for side in ('away','home'):
                m=self.cmd(m,side,'shootout_kick',{'player':self.ids[side][i]})
                self.assertEqual(m['status'],'playing')
        self.assertEqual(m['shootout']['score'],{'home':6,'away':6}); self.assertEqual(len(self.state(m,'away')['shootout_available']),7)
        m=self.cmd(m,'away','shootout_kick',{'player':self.ids['away'][0]}); self.assertEqual(m['status'],'playing')
        m=self.cmd(m,'home','shootout_kick',{'player':self.ids['home'][6]}); self.assertEqual(m['shootout']['winner'],'away'); self.assertEqual(m['shootout']['score'],{'home':6,'away':7})

    def test_shootout_not_used_when_winner_exists(self):
        self.seed(n=6); m=self.start(self.extra_draft(True,shootout=True))
        while m['phase']!='shoot': m=self.step(m)
        m=self.cmd(m,m['turn'],'shoot',{'use':True}); self.assertNotEqual(m['score']['home'],m['score']['away'])
        m=self.extra_until(m,lambda m:m['status']=='finished'); self.assertNotIn('shootout',m); self.assertEqual(m['round'],10)

if __name__=='__main__': unittest.main()
