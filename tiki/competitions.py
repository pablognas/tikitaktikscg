"""Cadastro de competições, edições e participantes. Grupos e agenda manual, independente do motor de partidas."""
from uuid import uuid4
from datetime import datetime, timezone, date
from pydantic import Field, StrictInt, model_validator, field_validator
from typing import Literal
from .editor import Model
from .store import one, all_data, require, dump, load, edition_open


class Competition(Model):
    name: str = Field(min_length=1)
    description: str | None = None


DEFAULT_TIE_BREAKERS = ['wins','goal_difference','goals_for','head_to_head','yellow_cards','red_cards']
TieBreaker = Literal['wins','goal_difference','goals_for','head_to_head','yellow_cards','red_cards']


class Edition(Model):
    competition_id: str = Field(min_length=1)
    season: str = Field(min_length=1)
    points_win: StrictInt = Field(default=3, ge=0)
    points_draw: StrictInt = Field(default=1, ge=0)
    points_loss: StrictInt = Field(default=0, ge=0)
    tie_breakers: list[TieBreaker] = Field(default_factory=lambda: DEFAULT_TIE_BREAKERS.copy(), max_length=6)

    @field_validator('tie_breakers')
    @classmethod
    def unique_criteria(cls, values):
        if len(set(values)) != len(values):
            raise ValueError('Critérios de desempate repetidos.')
        return values


class Participation(Model):
    edition_id: str = Field(min_length=1)
    team_id: str = Field(min_length=1)


class Group(Model):
    edition_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    visual_order: StrictInt = Field(default=0, ge=0, le=2147483647)


class MoveRequest(Model):
    group_id: str | None = Field(min_length=1)


class GroupMove(Model):
    participation_id: str = Field(min_length=1)
    from_group_id: str | None = Field(min_length=1)
    to_group_id: str | None = Field(min_length=1)
    sequence: StrictInt = Field(ge=1, le=2147483647)
    created_at: str = Field(min_length=1)

    @model_validator(mode='after')
    def valid_move(self):
        if self.from_group_id == self.to_group_id:
            raise ValueError('A origem e o destino devem ser diferentes.')
        if datetime.fromisoformat(self.created_at).utcoffset() is None:
            raise ValueError('O momento do registro exige fuso horário.')
        return self


class Participants(Model):
    team_ids: list[str]

    @model_validator(mode='after')
    def unique(self):
        if any(not tid for tid in self.team_ids) or len(set(self.team_ids)) != len(self.team_ids):
            raise ValueError('IDs de equipes vazios ou repetidos.')
        return self


def create_competition(db, body):
    data = {'id': uuid4().hex, **body.model_dump(mode='json')}
    db.execute('INSERT INTO competitions VALUES (?,?)', (data['id'], dump(data)))
    return data


def patch_competition(db, cid, patch):
    old = one(db, 'competitions', cid)
    data = {'id': cid, **Competition.model_validate({**{k:v for k,v in old.items() if k != 'id'}, **patch}).model_dump(mode='json')}
    db.execute('UPDATE competitions SET data=? WHERE id=?', (dump(data), cid))
    return data


def editions(db, cid=None):
    if cid is not None:
        one(db, 'competitions', cid)
    return [e for e in all_data(db, 'editions') if cid is None or e['competition_id'] == cid]


def participants(db, eid):
    one(db, 'editions', eid)
    return list_participations(db, eid)


def detail(db, eid):
    return {**one(db, 'editions', eid), 'participants': participants(db, eid), 'groups': groups(db, eid)}


def unique_season(db, cid, season, eid=None):
    require(not db.execute('SELECT 1 FROM editions WHERE competition_id=? AND season=? AND id<>?', (cid, season, eid or '')).fetchone(), 'Já existe uma edição desta competição para a temporada indicada.', 409)


def create_edition(db, body):
    one(db, 'competitions', body.competition_id)
    unique_season(db, body.competition_id, body.season)
    data = {'id': uuid4().hex, **body.model_dump(mode='json')}
    db.execute('INSERT INTO editions VALUES (?,?,?,?)', (data['id'], data['competition_id'], data['season'], dump(data)))
    return detail(db, data['id'])


def patch_edition(db, eid, patch):
    edition_open(db,eid)
    old = one(db, 'editions', eid)
    require('competition_id' not in patch, 'A competição de origem da edição é imutável.')
    data = {'id': eid, **Edition.model_validate({**{k:v for k,v in old.items() if k != 'id'}, **patch}).model_dump(mode='json')}
    require(data['season']==old['season'] or not db.execute('SELECT 1 FROM honours WHERE edition_id=?',(eid,)).fetchone(),'Temporada vinculada a título histórico.',409)
    unique_season(db, data['competition_id'], data['season'], eid)
    db.execute('UPDATE editions SET season=?, data=? WHERE id=?', (data['season'], dump(data), eid))
    return detail(db, eid)


def set_participants(db, eid, body):
    edition_open(db,eid)
    current = {p['team_id']:p for p in participants(db, eid)}
    for tid in body.team_ids:
        one(db, 'teams', tid)
    wanted = set(body.team_ids)
    for tid, p in current.items():
        if tid not in wanted:
            require(not db.execute('SELECT 1 FROM honours WHERE edition_id=? AND team_id=?',(eid,tid)).fetchone(),'Participante com título histórico.',409)
            require(not db.execute('SELECT 1 FROM group_moves WHERE participation_id=?', (p['id'],)).fetchone(), 'Participação com histórico de grupos não pode ser removida.', 409)
            require(not db.execute('SELECT 1 FROM fixtures WHERE edition_id=? AND (home_team_id=? OR away_team_id=?)', (eid,tid,tid)).fetchone(), 'Participação vinculada a confronto não pode ser removida.', 409)
            require(not db.execute('SELECT 1 FROM results WHERE edition_id=? AND (home_team_id=? OR away_team_id=?)',(eid,tid,tid)).fetchone(),'Participação com resultado oficial não pode ser removida.',409)
            db.execute('DELETE FROM participations WHERE id=?', (p['id'],))
    for tid in body.team_ids:
        if tid not in current:
            p = {'id': uuid4().hex, 'edition_id': eid, 'team_id': tid}
            db.execute('INSERT INTO participations VALUES (?,?,?,?)', (p['id'], eid, tid, dump(p)))
    return detail(db, eid)


def delete_competition(db, cid):
    one(db, 'competitions', cid)
    require(not db.execute('SELECT 1 FROM honours WHERE competition_id=?',(cid,)).fetchone(),'Competição vinculada a título histórico.',409)
    require(not db.execute('SELECT 1 FROM editions WHERE competition_id=?', (cid,)).fetchone(), 'Exclua explicitamente as edições antes de excluir a competição.', 409)
    db.execute('DELETE FROM competitions WHERE id=?', (cid,))
    return {'id': cid, 'deleted': True}


def delete_edition(db, eid):
    edition_open(db,eid)
    require(not db.execute('SELECT 1 FROM honours WHERE edition_id=?',(eid,)).fetchone(),'Edição vinculada a título histórico.',409)
    require(not fixtures(db, eid), 'Exclua explicitamente os confrontos antes de excluir a edição.', 409)
    require(not participants(db, eid), 'Remova explicitamente os participantes antes de excluir a edição.', 409)
    require(not groups(db, eid), 'Exclua explicitamente os grupos antes de excluir a edição.', 409)
    db.execute('DELETE FROM editions WHERE id=?', (eid,))
    return {'id': eid, 'deleted': True}


def groups(db, eid=None):
    if eid is not None:
        one(db, 'editions', eid)
    rows = all_data(db, 'competition_groups')
    return sorted((g for g in rows if eid is None or g['edition_id'] == eid), key=lambda g: (g['visual_order'], g['name'].casefold(), g['id']))


def unique_group_name(db, data, gid=None):
    require(not any(g['id'] != gid and g['name'].casefold() == data['name'].casefold() for g in groups(db, data['edition_id'])), 'Já existe grupo com esse nome nesta edição.', 409)


def create_group(db, body):
    edition_open(db,body.edition_id)
    data = {'id': uuid4().hex, **body.model_dump(mode='json')}
    unique_group_name(db, data)
    db.execute('INSERT INTO competition_groups VALUES (?,?,?,?,?)', (data['id'], data['edition_id'], data['name'], data['visual_order'], dump(data)))
    return data


def patch_group(db, gid, patch):
    old = one(db, 'competition_groups', gid)
    edition_open(db,old['edition_id'])
    require('edition_id' not in patch, 'A edição de origem do grupo é imutável.')
    data = {'id': gid, **Group.model_validate({**{k:v for k,v in old.items() if k != 'id'}, **patch}).model_dump(mode='json')}
    unique_group_name(db, data, gid)
    db.execute('UPDATE competition_groups SET name=?,visual_order=?,data=? WHERE id=?', (data['name'], data['visual_order'], dump(data), gid))
    return data


def delete_group(db, gid):
    edition_open(db,one(db, 'competition_groups', gid)['edition_id'])
    require(not db.execute('SELECT 1 FROM group_moves WHERE from_group_id=? OR to_group_id=?', (gid, gid)).fetchone(), 'Grupo com histórico de movimentações não pode ser excluído.', 409)
    db.execute('DELETE FROM competition_groups WHERE id=?', (gid,))
    return {'id':gid, 'deleted':True}


def list_participations(db, eid=None):
    # A última movimentação é a única fonte do grupo atual; ausência equivale a sem grupo.
    sql = """SELECT p.data, (SELECT m.to_group_id FROM group_moves m WHERE m.participation_id=p.id ORDER BY m.sequence DESC LIMIT 1) AS group_id FROM participations p"""
    rows = db.execute(sql + (' WHERE p.edition_id=?' if eid is not None else '') + ' ORDER BY p.id', (eid,) if eid is not None else ())
    return [{**load(r['data']), 'group_id':r['group_id']} for r in rows]


def group_history(db, pid=None, eid=None):
    if pid is not None:
        one(db, 'participations', pid)
    if eid is not None:
        one(db, 'editions', eid)
    return [load(r['data']) for r in db.execute("""SELECT m.data FROM group_moves m JOIN participations p ON p.id=m.participation_id WHERE (? IS NULL OR p.id=?) AND (? IS NULL OR p.edition_id=?) ORDER BY p.id,m.sequence""", (pid,pid,eid,eid))]


def move_participant(db, pid, body):
    p = one(db, 'participations', pid)
    edition_open(db,p['edition_id'])
    if body.group_id is not None:
        g = one(db, 'competition_groups', body.group_id)
        require(g['edition_id'] == p['edition_id'], 'Grupo pertence a outra edição.')
    previous = db.execute('SELECT to_group_id,sequence FROM group_moves WHERE participation_id=? ORDER BY sequence DESC LIMIT 1', (pid,)).fetchone()
    current = previous['to_group_id'] if previous else None
    if current != body.group_id:
        data = {'id':uuid4().hex, 'participation_id':pid, 'from_group_id':current, 'to_group_id':body.group_id, 'sequence':previous['sequence']+1 if previous else 1, 'created_at':datetime.now(timezone.utc).isoformat()}
        db.execute('INSERT INTO group_moves VALUES (?,?,?,?,?,?)', (data['id'],pid,current,body.group_id,data['sequence'],dump(data)))
    return {**p,'group_id':body.group_id}


def check_group_history(db):
    # Restore: valida encadeamento completo inclusive após merge parcial, sem inferir movimentos.
    names=set()
    for g in groups(db):
        key=(g['edition_id'],g['name'].casefold())
        require(key not in names, 'Nomes de grupos repetidos na edição.'); names.add(key)
    current={}
    for m in group_history(db):
        pid=m['participation_id']; p=one(db,'participations',pid)
        previous,seq=current.get(pid,(None,0))
        require(m['sequence']==seq+1 and m['from_group_id']==previous and m['from_group_id']!=m['to_group_id'], 'Histórico de grupos descontínuo ou inconsistente.')
        for gid in (m['from_group_id'],m['to_group_id']):
            if gid is not None:
                require(one(db,'competition_groups',gid)['edition_id']==p['edition_id'], 'Movimentação referencia grupo de outra edição.')
        current[pid]=(m['to_group_id'],m['sequence'])


class Fixture(Model):
    edition_id: str = Field(min_length=1)
    home_team_id: str = Field(min_length=1)
    away_team_id: str = Field(min_length=1)
    round: str | None = Field(default=None, min_length=1)
    week: StrictInt | None = Field(default=None, ge=1, le=2147483647)
    date: str | None = None
    notes: str | None = None
    status: Literal['scheduled','cancelled'] = 'scheduled'

    @field_validator('date')
    @classmethod
    def valid_date(cls, value):
        if value is not None and date.fromisoformat(value).isoformat() != value:
            raise ValueError('Use a data no formato AAAA-MM-DD.')
        return value

    @model_validator(mode='after')
    def distinct(self):
        if self.home_team_id == self.away_team_id:
            raise ValueError('Mandante e visitante devem ser distintos.')
        return self


def check_fixture(db, data):
    one(db, 'editions', data['edition_id'])
    for team in (data['home_team_id'],data['away_team_id']):
        require(db.execute('SELECT 1 FROM participations WHERE edition_id=? AND team_id=?',(data['edition_id'],team)).fetchone(), 'Os dois clubes devem participar da mesma edição.')


def fixtures(db, eid=None, team_id=None, round_label=None, status=None):
    if eid is not None: one(db,'editions',eid)
    if team_id is not None: one(db,'teams',team_id)
    rows = [load(r['data']) for r in db.execute('SELECT data FROM fixtures WHERE (? IS NULL OR edition_id=?) AND (? IS NULL OR home_team_id=? OR away_team_id=?) AND (? IS NULL OR status=?)', (eid,eid,team_id,team_id,team_id,status,status))]
    return sorted((r for r in rows if round_label is None or r['round']==round_label), key=lambda r:(r['week'] is None,r['week'] or 0,r['date'] is None,r['date'] or '',r['round'] or '',r['id']))


def create_fixture(db, body):
    edition_open(db,body.edition_id)
    data = {'id':uuid4().hex, **body.model_dump(mode='json')}
    check_fixture(db,data)
    db.execute('INSERT INTO fixtures VALUES (?,?,?,?,?,?)',(data['id'],data['edition_id'],data['home_team_id'],data['away_team_id'],data['status'],dump(data)))
    return data


def patch_fixture(db, fid, patch):
    old=one(db,'fixtures',fid)
    edition_open(db,old['edition_id'])
    require('edition_id' not in patch, 'A edição de origem do confronto é imutável.')
    data={'id':fid,**Fixture.model_validate({**{k:v for k,v in old.items() if k!='id'},**patch}).model_dump(mode='json')}
    check_fixture(db,data)
    if db.execute("SELECT 1 FROM matches WHERE json_extract(data,'$.fixture_id')=? AND status!='cancelled'",(fid,)).fetchone():
        require(data==old,'Confronto vinculado a partida do motor; cancele a partida antes de editar a agenda.',409)
    if db.execute('SELECT 1 FROM results WHERE fixture_id=?',(fid,)).fetchone():
        require(all(data[k]==old[k] for k in ('home_team_id','away_team_id','status')), 'Corrija ou exclua o resultado antes de alterar clubes ou situação do confronto.',409)
    db.execute('UPDATE fixtures SET home_team_id=?,away_team_id=?,status=?,data=? WHERE id=?',(data['home_team_id'],data['away_team_id'],data['status'],dump(data),fid))
    return data


def delete_fixture(db,fid):
    edition_open(db,one(db,'fixtures',fid)['edition_id'])
    require(not db.execute("SELECT 1 FROM matches WHERE json_extract(data,'$.fixture_id')=? AND status!='cancelled'",(fid,)).fetchone(),'Confronto vinculado a partida do motor.',409)
    require(not db.execute('SELECT 1 FROM results WHERE fixture_id=?',(fid,)).fetchone(),'Exclua explicitamente o resultado antes de excluir o confronto.',409)
    db.execute('DELETE FROM fixtures WHERE id=?',(fid,))
    return {'id':fid,'deleted':True}
