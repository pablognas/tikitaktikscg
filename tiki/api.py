"""API global: único ponto de entrada; coordena edição, partidas e SQLite."""
import os
from pathlib import Path
from uuid import uuid4
from typing import Literal
from fastapi import FastAPI, Body, Query, Request
from starlette.concurrency import run_in_threadpool
import re
from fastapi.responses import JSONResponse, Response, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, StrictInt, StrictBool, ValidationError, model_validator
from . import editor, match_engine as game, report, data_export, data_import, competitions as comp, history, statistics, honours, profiles, head_to_head
from .store import init, transaction, one, all_data, require, RuleError, dump, load, edition_open

class CreateMatch(editor.Model):
    home: str; away: str
    minutes: list[StrictInt]=Field(min_length=10,max_length=10)
    referee_id: str
    second_half_possession: Literal['home','away','opposite']
    first_possession: Literal['home','away','random']
    reserve_limit: StrictInt=Field(ge=0,le=5)
    sub_limit: StrictInt=Field(ge=0,le=5)
    competition: str|None=None
    fixture_id: str|None=Field(default=None,min_length=1)
    shootout_enabled: StrictBool=False
    extra_time_enabled: StrictBool=False
    extra_time_minutes: list[StrictInt]|None=None
class Prepare(editor.Model):
    lineup: editor.Lineup|None=None
    conditions: dict[str,editor.Condition]=Field(default_factory=dict)
class Version(editor.Model):
    version: StrictInt=Field(ge=0)
class Cmd(Version):
    side: Literal['home','away']; action: Literal['choose','choose_player','choose_action','rough','shoot','renew','draw','discard','reorganize','penalty','replace_expulsion','replace_keeper','substitute','shootout_kick','shootout_reduce']; data: dict=Field(default_factory=dict)
class Cancel(Version):
    reason: str=Field(min_length=1)

def create_app(db_path=None):
    path=Path(db_path or os.getenv('TIKI_DB','data/tiki.sqlite3')); init(path)
    with transaction(path,True) as db: history.backfill(db); history.check_links(db); editor.check_coach_players(db)
    app=FastAPI(title='Tiki-Taktiks Card Game — API Global',version='0.10.0-dev.13',description='Protótipo local; edição administrativa e motor de partidas independentes.')
    @app.exception_handler(RuleError)
    async def rule_error(request,exc): return JSONResponse(status_code=exc.status,content={'detail':str(exc)})
    @app.exception_handler(ValidationError)
    async def validation_error(request,exc): return JSONResponse(status_code=422,content={'detail':str(exc)})
    web_dir=Path(__file__).resolve().parent.parent / 'web'
    app.mount('/ui/assets', StaticFiles(directory=web_dir), name='ui-assets')
    @app.get('/', include_in_schema=False)
    @app.get('/ui', include_in_schema=False)
    def interface(): return FileResponse(web_dir / 'index.html')
    @app.get('/api-info')
    def root(): return {'name':'Tiki-Taktiks Card Game','version':'0.10.0-dev.13','docs':'/docs','status':'playtest','modules':['editor','match_engine','competitions','history','statistics','honours','profiles','head_to_head']}
    @app.get('/data/export',tags=['Dados'],response_class=Response)
    def export_data(format:Literal['json','sqlite']='json',scope:Literal['all','teams','players','referees','transfers','matches','competitions','editions','participations','competition_groups','group_moves','fixtures','results','honours','coaches']='all'):
        """Exportação administrativa. Pode conter decks e escolhas secretas de partidas ativas."""
        require(format!='sqlite' or scope=='all','Backup SQLite deve incluir o banco completo.')
        return data_export.download(path,format,scope)
    @app.post('/data/import',tags=['Dados'])
    async def import_data(request:Request, mode:Literal['merge','replace']='merge', preview:bool=True, confirm:bool=False):
        """Envie o arquivo JSON ou SQLite como corpo binário. Preview não altera dados."""
        raw=bytearray()
        async for chunk in request.stream():
            require(len(raw)+len(chunk)<=data_import.MAX_BYTES,'Arquivo maior que 100 MiB.',413)
            raw.extend(chunk)
        return await run_in_threadpool(data_import.restore,path,bytes(raw),mode,preview,confirm)
    @app.get('/data/backups/{name}',tags=['Dados'])
    def download_import_backup(name:str):
        require(re.fullmatch(r'before-import-\d{8}-\d{6}-[0-9a-f]{8}\.sqlite3',name) is not None,'Nome de backup inválido.',404)
        target=path.parent/'backups'/name
        require(target.is_file(),'Backup inexistente.',404)
        return FileResponse(target,filename=name,media_type='application/vnd.sqlite3',headers={'Cache-Control':'no-store'})
    @app.get('/honours',tags=['Títulos'])
    def list_honours(team_id:str|None=None,edition_id:str|None=None):
        with transaction(path) as db: return honours.titles(db,team_id,edition_id)
    @app.post('/honours',status_code=201,tags=['Títulos'])
    def create_honour(body:honours.HistoricalTitle):
        with transaction(path,True) as db: return honours.manual(db,body)
    @app.patch('/honours/{hid}',tags=['Títulos'])
    def patch_honour(hid:str,body:honours.HistoricalTitle,confirm:bool=False):
        require(confirm,'Confirme a correção do título.',409)
        with transaction(path,True) as db: return honours.manual(db,body,hid)
    @app.delete('/honours/{hid}',tags=['Títulos'])
    def delete_honour(hid:str,confirm:bool=False):
        with transaction(path,True) as db: return honours.delete(db,hid,confirm)
    @app.post('/editions/{eid}/close',tags=['Títulos'])
    def close_edition(eid:str,body:honours.CloseEdition):
        with transaction(path,True) as db: return honours.close(db,eid,body)
    @app.post('/editions/{eid}/reopen',tags=['Títulos'])
    def reopen_edition(eid:str,body:honours.ReopenEdition):
        with transaction(path,True) as db: return honours.reopen(db,eid,body)
    @app.get('/competitions',tags=['Competições'])
    def list_competitions():
        with transaction(path) as db: return all_data(db,'competitions')
    @app.post('/competitions',status_code=201,tags=['Competições'])
    def create_competition(body:comp.Competition):
        with transaction(path,True) as db: return comp.create_competition(db,body)
    @app.get('/competitions/{cid}',tags=['Competições'])
    def get_competition(cid:str):
        with transaction(path) as db: return {**one(db,'competitions',cid),'editions':comp.editions(db,cid)}
    @app.patch('/competitions/{cid}',tags=['Competições'])
    def patch_competition(cid:str,body:dict=Body(...)):
        with transaction(path,True) as db: return comp.patch_competition(db,cid,body)
    @app.delete('/competitions/{cid}',tags=['Competições'])
    def delete_competition(cid:str):
        with transaction(path,True) as db: return comp.delete_competition(db,cid)
    @app.get('/editions',tags=['Competições'])
    def list_editions(competition_id:str|None=None):
        with transaction(path) as db: return comp.editions(db,competition_id)
    @app.post('/editions',status_code=201,tags=['Competições'])
    def create_edition(body:comp.Edition):
        with transaction(path,True) as db: return comp.create_edition(db,body)
    @app.get('/editions/{eid}',tags=['Competições'])
    def get_edition(eid:str):
        with transaction(path) as db: return comp.detail(db,eid)
    @app.get('/editions/{eid}/standings',tags=['Competições'])
    def get_standings(eid:str):
        with transaction(path) as db: return statistics.standings(db,eid)
    @app.patch('/editions/{eid}',tags=['Competições'])
    def patch_edition(eid:str,body:dict=Body(...)):
        with transaction(path,True) as db: return comp.patch_edition(db,eid,body)
    @app.delete('/editions/{eid}',tags=['Competições'])
    def delete_edition(eid:str):
        with transaction(path,True) as db: return comp.delete_edition(db,eid)
    @app.get('/participations',tags=['Competições'])
    def list_participations(edition_id:str|None=None):
        with transaction(path) as db: return comp.list_participations(db) if edition_id is None else comp.participants(db,edition_id)
    @app.put('/editions/{eid}/participants',tags=['Competições'])
    def set_participants(eid:str,body:comp.Participants):
        with transaction(path,True) as db: return comp.set_participants(db,eid,body)
    @app.get('/competition_groups',tags=['Competições'])
    def list_groups(edition_id:str|None=None):
        with transaction(path) as db: return comp.groups(db,edition_id)
    @app.post('/competition_groups',status_code=201,tags=['Competições'])
    def create_group(body:comp.Group):
        with transaction(path,True) as db: return comp.create_group(db,body)
    @app.patch('/competition_groups/{gid}',tags=['Competições'])
    def patch_group(gid:str,body:dict=Body(...)):
        with transaction(path,True) as db: return comp.patch_group(db,gid,body)
    @app.delete('/competition_groups/{gid}',tags=['Competições'])
    def delete_group(gid:str):
        with transaction(path,True) as db: return comp.delete_group(db,gid)
    @app.get('/group_moves',tags=['Competições'])
    def group_history(participation_id:str|None=None,edition_id:str|None=None):
        with transaction(path) as db: return comp.group_history(db,participation_id,edition_id)
    @app.put('/participations/{pid}/group',tags=['Competições'])
    def move_participant(pid:str,body:comp.MoveRequest):
        with transaction(path,True) as db: return comp.move_participant(db,pid,body)
    @app.get('/fixtures',tags=['Competições'])
    def list_fixtures(edition_id:str|None=None,team_id:str|None=None,round:str|None=None,status:Literal['scheduled','cancelled']|None=None):
        with transaction(path) as db: return comp.fixtures(db,edition_id,team_id,round,status)
    @app.post('/fixtures',status_code=201,tags=['Competições'])
    def create_fixture(body:comp.Fixture):
        with transaction(path,True) as db: return comp.create_fixture(db,body)
    @app.get('/fixtures/{fid}',tags=['Competições'])
    def get_fixture(fid:str):
        with transaction(path) as db: return one(db,'fixtures',fid)
    @app.patch('/fixtures/{fid}',tags=['Competições'])
    def patch_fixture(fid:str,body:dict=Body(...)):
        with transaction(path,True) as db: return comp.patch_fixture(db,fid,body)
    @app.delete('/fixtures/{fid}',tags=['Competições'])
    def delete_fixture(fid:str):
        with transaction(path,True) as db: return comp.delete_fixture(db,fid)
    @app.get('/results',tags=['Histórico esportivo'])
    def list_results(edition_id:str|None=None,team_id:str|None=None,fixture_id:str|None=None):
        with transaction(path) as db: return history.results(db,edition_id,team_id,fixture_id)
    @app.post('/results',status_code=201,tags=['Histórico esportivo'])
    def create_result(body:history.Result):
        require(body.origin=='manual' and body.match_id is None,'Use o motor ou a vinculação explícita para resultados jogados.')
        with transaction(path,True) as db: return history.save(db,body)
    @app.get('/results/{rid}',tags=['Histórico esportivo'])
    def get_result(rid:str):
        with transaction(path) as db: return one(db,'results',rid)
    @app.patch('/results/{rid}',tags=['Histórico esportivo'])
    def patch_result(rid:str,body:dict=Body(...),confirm:bool=False):
        with transaction(path,True) as db: return history.patch(db,rid,body,confirm)
    @app.delete('/results/{rid}',tags=['Histórico esportivo'])
    def delete_result(rid:str,confirm:bool=False):
        with transaction(path,True) as db: return history.delete(db,rid,confirm)
    @app.get('/referees',tags=['Árbitros'])
    def referees():
        with transaction(path) as db: return all_data(db,'referees')
    @app.post('/referees',status_code=201,tags=['Árbitros'])
    def create_referee(body:editor.Referee):
        with transaction(path,True) as db: return editor.create_referee(db,body)
    @app.get('/referees/{rid}',tags=['Árbitros'])
    def get_referee(rid:str):
        with transaction(path) as db: return one(db,'referees',rid)
    @app.patch('/referees/{rid}',tags=['Árbitros'])
    def patch_referee(rid:str,body:dict=Body(...)):
        with transaction(path,True) as db: return editor.update_referee(db,rid,body)
    @app.get('/coaches',tags=['Treinadores'])
    def coaches(nationality:str|None=None):
        with transaction(path) as db: return [c for c in all_data(db,'coaches') if not editor.country_key(nationality) or editor.country_key(c['nationality'])==editor.country_key(nationality)]
    @app.post('/coaches',status_code=201,tags=['Treinadores'])
    def create_coach(body:editor.Coach):
        with transaction(path,True) as db: return editor.save_coach(db,body)
    @app.get('/coaches/{cid}',tags=['Treinadores'])
    def get_coach(cid:str):
        with transaction(path) as db: return one(db,'coaches',cid)
    @app.get('/coaches/{cid}/home',tags=['Treinadores'])
    def coach_home(cid:str,team_id:str|None=None,competition:str|None=None):
        with transaction(path) as db: return profiles.coach_home(db,cid,team_id,competition)
    @app.put('/coaches/{cid}/player',tags=['Treinadores'])
    def enable_coach_player(cid:str,body:editor.CoachPlayer):
        with transaction(path,True) as db: return editor.enable_coach_player(db,cid,body)
    @app.delete('/coaches/{cid}/player',tags=['Treinadores'])
    def disable_coach_player(cid:str):
        with transaction(path,True) as db: return editor.disable_coach_player(db,cid)
    @app.patch('/coaches/{cid}',tags=['Treinadores'])
    def patch_coach(cid:str,body:dict=Body(...)):
        with transaction(path,True) as db: return editor.update_coach(db,cid,body)
    @app.delete('/coaches/{cid}',tags=['Treinadores'])
    def delete_coach(cid:str):
        with transaction(path,True) as db: return editor.delete_coach(db,cid)
    @app.get('/teams',tags=['Edição'])
    def teams():
        with transaction(path) as db: return all_data(db,'teams')
    @app.post('/teams',status_code=201,tags=['Edição'])
    def create_team(body:editor.Team):
        with transaction(path,True) as db: return editor.create_team(db,body)
    @app.get('/teams/{tid}/home',tags=['Perfis'])
    def club_home(tid:str,competition:str|None=None):
        with transaction(path) as db: return profiles.club_home(db,tid,competition)
    @app.get('/head-to-head/{first}/{second}',tags=['Retrospectos'])
    def get_head_to_head(first:str,second:str,competition:str|None=None,season:str|None=None,home_team_id:str|None=None):
        with transaction(path) as db: return head_to_head.comparison(db,first,second,competition,season,home_team_id)
    @app.get('/players/{pid}/home',tags=['Perfis'])
    def player_home(pid:str,team_id:str|None=None,competition:str|None=None):
        with transaction(path) as db: return profiles.player_home(db,pid,team_id,competition)
    @app.get('/teams/{tid}',tags=['Edição'])
    def get_team(tid:str):
        with transaction(path) as db: return {**one(db,'teams',tid),'roster':editor.roster(db,tid)}
    @app.patch('/teams/{tid}',tags=['Edição'])
    def patch_team(tid:str,body:editor.TeamPatch):
        with transaction(path,True) as db: return editor.update_team(db,tid,body)
    @app.put('/teams/{tid}/default-lineup',tags=['Edição'])
    def lineup(tid:str,body:editor.Lineup):
        with transaction(path,True) as db: return editor.set_lineup(db,tid,body)
    @app.get('/players',tags=['Edição'])
    def players(team_id:str|None=None,free:bool=False,sort_by:Literal['defense','ctrl','atk','ovr']|None=None,group_position:bool=True,nationality:str|None=None,printed_country:str|None=None,origin_operator:Literal['and','or']='and'):
        with transaction(path) as db:
            return editor.sorted_players((p for p in all_data(db,'players') if (not free or (p['team_id'] is None and not editor.is_coach_player(p['id']))) and (team_id is None or p['team_id']==team_id) and editor.matches_player_origins(p,nationality,printed_country,origin_operator)),sort_by,group_position)
    @app.post('/players',status_code=201,tags=['Edição'])
    def create_player(body:editor.Player):
        with transaction(path,True) as db: return editor.create_player(db,body)
    @app.get('/players/{pid}',tags=['Edição'])
    def get_player(pid:str):
        with transaction(path) as db: return one(db,'players',pid)
    @app.patch('/players/{pid}',tags=['Edição'])
    def patch_player(pid:str,body:dict=Body(...)):
        with transaction(path,True) as db: return editor.update_player(db,pid,body)
    @app.delete('/players/{pid}',tags=['Edição'])
    def delete_player(pid:str):
        """Exclusão definitiva do cadastro; preserva registros históricos."""
        with transaction(path,True) as db: return editor.delete_player(db,pid)
    @app.post('/players/{pid}/transfer',tags=['Edição'])
    def transfer(pid:str,body:editor.Transfer):
        with transaction(path,True) as db: return editor.transfer(db,pid,body)
    @app.get('/transfers',tags=['Edição'])
    def transfers():
        with transaction(path) as db: return [{'id':r['id'],'created_at':r['created_at'],**load(r['data'])} for r in db.execute('SELECT * FROM transfers ORDER BY id')]
    def save(db,mid,state,version):
        db.execute('UPDATE matches SET data=?,status=?,version=? WHERE id=?',(dump(state),state['status'],version,mid))
    def read_match(db,mid):
        row=db.execute('SELECT * FROM matches WHERE id=?',(mid,)).fetchone(); require(row is not None,'Partida inexistente.',404)
        return load(row['data']),row['version']
    def view(mid,s,v,side=None):
        result=game.public_view(s,side) if 'sides' in s else s.copy()
        result['initial_lineups']=report.initial_lineups(s)
        return {'id':mid,'version':v,**result}
    def check_version(v,expected): require(v==expected,'Versão desatualizada. Consulte novamente a partida.',409)
    @app.post('/matches',status_code=201,tags=['Partidas'])
    def create_match(body:CreateMatch):
        require(body.home!=body.away,'Equipes devem ser distintas.')
        require(all(b-a>=5 for a,b in zip(body.minutes,body.minutes[1:])) and body.minutes[0]==0,'Minutos-base devem começar em 0 e ter intervalo mínimo de 5 minutos.')
        extra_minutes=game.extra_schedule(body.minutes,body.extra_time_enabled,body.extra_time_minutes)
        with transaction(path,True) as db:
            h=one(db,'teams',body.home); a=one(db,'teams',body.away)
            fixture=None
            if body.fixture_id:
                fixture=history.available_fixture(db,body.fixture_id,body.home,body.away)
                edition_open(db,fixture['edition_id'])
                require(not db.execute('SELECT 1 FROM results WHERE fixture_id=?',(body.fixture_id,)).fetchone(),'Confronto já possui resultado oficial.',409)
            s={**body.model_dump(mode='json'),'extra_time_minutes':extra_minutes,'keeper_rules_version':2,'duel_rules_version':2,'flow_version':2,'timeline_version':2,'penalty_grid_cols':6,'referee':one(db,'referees',body.referee_id),'status':'draft','team_names':{'home':h['name'],'away':a['name']},'preparation':{'home':{'lineup':h['default_lineup'],'conditions':{}},'away':{'lineup':a['default_lineup'],'conditions':{}}}}
            if fixture: s['competition']=history.fixture_metadata(db,fixture)['competition_name']
            else: s.pop('fixture_id',None)
            mid=uuid4().hex; db.execute('INSERT INTO matches VALUES(?,?,?,?,?,?)',(mid,body.home,body.away,'draft',0,dump(s))); return view(mid,s,0)
    @app.get('/matches',tags=['Partidas'])
    def matches():
        with transaction(path) as db:
            return [{'id':r['id'],'home':r['home'],'away':r['away'],'status':r['status'],'version':r['version'],'score':load(r['data']).get('score'),'official_score':load(r['data']).get('official_score'),'shootout_score':load(r['data']).get('shootout',{}).get('score'),'shootout_winner':load(r['data']).get('shootout',{}).get('winner'),'fixture_id':load(r['data']).get('fixture_id')} for r in db.execute('SELECT * FROM matches ORDER BY rowid')]
    @app.get('/matches/{mid}',tags=['Partidas'])
    def get_match(mid:str,side:Literal['home','away']|None=None):
        with transaction(path) as db:
            s,v=read_match(db,mid); return view(mid,s,v,side)
    @app.delete('/matches/{mid}',tags=['Partidas'])
    def delete_match(mid:str,version:int=Query(...,ge=0)):
        """Exclui definitivamente a súmula/auditoria; preserva o resultado esportivo desvinculado, sem desfazer condições físicas."""
        with transaction(path,True) as db:
            s,v=read_match(db,mid)
            check_version(v,version)
            require(s['status'] in ('finished','cancelled'),'Cancele a partida antes de excluí-la. Só partidas encerradas ou canceladas podem ser excluídas.',409)
            history.detach_on_delete(db,mid)
            db.execute('DELETE FROM matches WHERE id=?',(mid,))
            return {'id':mid,'deleted':True,'previous_status':s['status']}
    @app.put('/matches/{mid}/prepare/{side}',tags=['Partidas'])
    def prepare(mid:str,side:Literal['home','away'],body:Prepare,version:int=Query(...,ge=0)):
        with transaction(path,True) as db:
            s,v=read_match(db,mid); check_version(v,version); require(s['status']=='draft','Preparação encerrada.',409)
            ls=body.lineup.model_dump(mode='json') if body.lineup else s['preparation'][side]['lineup']; require(ls is not None,'Informe a escalação.')
            ls=editor.validate_lineup(db,s[side],ls); require(len(ls['reserves'])<=s['reserve_limit'],'Limite de reservas excedido.')
            ids={ls['goalkeeper'],*ls['outfield'],*ls['reserves']}; require(set(body.conditions)<=ids,'Condição de atleta não relacionado.')
            s['preparation'][side]={'lineup':ls,'conditions':{k:c.model_dump() for k,c in body.conditions.items()}}
            save(db,mid,s,v+1); return view(mid,s,v+1)
    @app.post('/matches/{mid}/start',tags=['Partidas'])
    def start(mid:str,body:Version):
        with transaction(path,True) as db:
            s,v=read_match(db,mid); check_version(v,body.version); require(s['status']=='draft','Partida já iniciada.',409); editor.unlocked(db,s['home'],s['away'])
            lineups={}; players={}
            for side in game.SIDES:
                prep=s['preparation'][side]; require(prep['lineup'] is not None,f'Escalação de {side} não definida.')
                ls=editor.validate_lineup(db,s[side],prep['lineup']); lineups[side]=ls
                for pid in [ls['goalkeeper'],*ls['outfield'],*ls['reserves']]:
                    p=one(db,'players',pid); c=prep['conditions'].get(pid,p['condition']); require(c is not None,f'Condição inicial não informada: {p["name"]} ({pid}).'); p['condition']=editor.Condition.model_validate(c).model_dump(); players[pid]=p
            state=game.new_match(s['home'],s['away'],lineups,players,s['minutes'],s['referee'],s['second_half_possession'],s['reserve_limit'],s['sub_limit'],s['first_possession'],s.get('timeline_version',1),6,s.get('flow_version',2),s.get('duel_rules_version',2),s.get('keeper_rules_version',2),s.get('extra_time_enabled',False),s.get('extra_time_minutes'),s.get('shootout_enabled',False)); state['competition']=s['competition']; state['referee_id']=s['referee_id']; state['team_names']=s.get('team_names') or {side:one(db,'teams',s[side])['name'] for side in game.SIDES}
            if s.get('fixture_id'): state['fixture_id']=s['fixture_id']
            save(db,mid,state,v+1); return view(mid,state,v+1)
    @app.post('/matches/{mid}/commands',tags=['Partidas'])
    def command(mid:str,body:Cmd):
        with transaction(path,True) as db:
            s,v=read_match(db,mid); check_version(v,body.version); require(s['status']=='playing','Partida não está ativa.',409)
            game.command(s,body.side,body.action,body.data)
            if s['status']=='finished':
                for pid,p in s['players'].items():
                    original=one(db,'players',pid); original['condition']=p['condition']; db.execute('UPDATE players SET data=? WHERE id=?',(dump(original),pid))
            save(db,mid,s,v+1)
            if s['status']=='finished': history.snapshot_result(db,mid,s)
            return view(mid,s,v+1,body.side)
    @app.post('/matches/{mid}/cancel',tags=['Partidas'])
    def cancel(mid:str,body:Cancel):
        with transaction(path,True) as db:
            s,v=read_match(db,mid); check_version(v,body.version); require(s['status'] in ('draft','playing'),'Partida já encerrada.',409)
            s['status']='cancelled'; s['phase']='cancelled'; s['turn']=None; s['cancel_reason']=body.reason
            s.pop('fixture_id',None)
            save(db,mid,s,v+1); return view(mid,s,v+1)
    @app.put('/matches/{mid}/fixture/{fid}',tags=['Partidas'])
    def link_fixture(mid:str,fid:str,confirm:bool=False):
        with transaction(path,True) as db: return history.link(db,mid,fid,confirm)
    @app.get('/matches/{mid}/audit',tags=['Partidas'])
    def audit(mid:str):
        with transaction(path) as db:
            s,v=read_match(db,mid); require(s['status'] in ('finished','cancelled'),'Auditoria integral disponível só após encerramento/cancelamento.',409); return {'id':mid,'version':v,**s}
    @app.get('/matches/{mid}/export',tags=['Partidas'],response_class=Response,
             responses={200:{'content':{'application/json':{},'text/plain':{}},'description':'Arquivo de eventos para download'}})
    def export(mid:str,format:Literal['txt','json']='txt'):
        """Baixa os eventos já registrados, inclusive de partidas em andamento."""
        with transaction(path) as db:
            s,v=read_match(db,mid)
            names=s.get('team_names') or {side:one(db,'teams',s[side])['name'] for side in game.SIDES}
            result=report.build(mid,s,v,names)
            headers={'Content-Disposition':f'attachment; filename="tiki-match-{mid}.{format}"','Cache-Control':'no-store'}
            if format=='json':
                return JSONResponse(result,headers=headers)
            return Response(report.as_text(result),media_type='text/plain',headers=headers)
    return app
