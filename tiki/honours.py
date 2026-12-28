"""Explicit titles and edition closure; standings never award titles."""
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4
from pydantic import Field, StrictBool, model_validator
from .editor import Model
from .store import one, all_data, require, dump, edition_open
from . import statistics

class Honour(Model):
    team_id: str = Field(min_length=1)
    competition_id: str | None = Field(default=None,min_length=1)
    edition_id: str | None = Field(default=None,min_length=1)
    competition_name: str = Field(min_length=1)
    season: str = Field(min_length=1)
    notes: str | None = None
    origin: Literal['manual','confirmed'] = 'manual'
    withdrawn: StrictBool = False
    confirmed_at: str | None = None
    reopened_at: str | None = None

    @model_validator(mode='after')
    def valid_state(self):
        if self.origin=='confirmed':
            if not self.edition_id or not self.competition_id or not self.confirmed_at:
                raise ValueError('Homologação exige edição, competição e momento de confirmação.')
            if self.withdrawn != (self.reopened_at is not None):
                raise ValueError('Reabertura inconsistente.')
        elif self.withdrawn or self.confirmed_at is not None or self.reopened_at is not None:
            raise ValueError('Título manual não possui homologação ou reabertura.')
        for stamp in (self.confirmed_at,self.reopened_at):
            if stamp is not None and datetime.fromisoformat(stamp).utcoffset() is None:
                raise ValueError('Momento exige fuso horário.')
        return self

class HistoricalTitle(Model):
    team_id: str = Field(min_length=1)
    competition_id: str | None = Field(default=None,min_length=1)
    edition_id: str | None = Field(default=None,min_length=1)
    competition_name: str | None = Field(default=None,min_length=1)
    season: str | None = Field(default=None,min_length=1)
    notes: str | None = None

class CloseEdition(Model):
    team_id: str = Field(min_length=1)
    confirm: StrictBool = False
    notes: str | None = None

class ReopenEdition(Model):
    confirm: StrictBool = False


def stamp(): return datetime.now(timezone.utc).isoformat()
def key(s): return ' '.join(s.split()).casefold()

def titles(db, team_id=None, edition_id=None):
    if team_id is not None: one(db,'teams',team_id)
    if edition_id is not None: one(db,'editions',edition_id)
    return [h for h in all_data(db,'honours') if (team_id is None or h['team_id']==team_id) and (edition_id is None or h['edition_id']==edition_id)]

def same_title(a,b):
    if a['edition_id'] and a['edition_id']==b['edition_id']: return True
    if key(a['season'])!=key(b['season']): return False
    if a['competition_id'] and b['competition_id']:
        return a['competition_id']==b['competition_id']
    return key(a['competition_name'])==key(b['competition_name'])

def check_title(db,h):
    one(db,'teams',h['team_id'])
    if h['competition_id']: one(db,'competitions',h['competition_id'])
    if h['edition_id']:
        e=one(db,'editions',h['edition_id'])
        require(h['competition_id']==e['competition_id'] and h['season']==e['season'],'Título incompatível com a edição.')
        require(db.execute('SELECT 1 FROM participations WHERE edition_id=? AND team_id=?',(e['id'],h['team_id'])).fetchone(),'Campeão deve estar inscrito na edição.')
    require(not any(other['id']!=h['id'] and same_title(h,other) for other in titles(db)), 'Já existe título para esta competição e temporada; corrija o registro existente.',409)


def write(db,h,existing=False):
    check_title(db,h)
    args=(h['team_id'],h['competition_id'],h['edition_id'],dump(h),h['id'])
    if existing: db.execute('UPDATE honours SET team_id=?,competition_id=?,edition_id=?,data=? WHERE id=?',args)
    else: db.execute('INSERT INTO honours(team_id,competition_id,edition_id,data,id) VALUES (?,?,?,?,?)',args)
    return h


def manual(db,body,hid=None):
    if hid:
        old=one(db,'honours',hid)
        require(old['origin']=='manual','Reabra a edição para corrigir a homologação; use o encerramento para reconfirmar.',409)
        edition_open(db,old['edition_id'])
    d=body.model_dump()
    if d['edition_id']:
        e=one(db,'editions',d['edition_id']); edition_open(db,e['id'])
        require(d['competition_id'] in (None,e['competition_id']) and d['season'] in (None,e['season']),'Competição ou temporada incompatível com a edição.')
        d.update(competition_id=e['competition_id'],season=e['season'])
    if d['competition_id']:
        c=one(db,'competitions',d['competition_id']); d['competition_name']=c['name']
    require(bool(d['competition_name'] and d['season']),'Informe competição e temporada históricas.')
    h={'id':hid or uuid4().hex,**Honour.model_validate(d).model_dump(mode='json')}
    return write(db,h,hid is not None)


def delete(db,hid,confirm):
    h=one(db,'honours',hid)
    require(confirm,'Confirme a exclusão do título.',409)
    require(h['origin']=='manual' or h['withdrawn'],'Reabra a edição antes de excluir a homologação.',409)
    edition_open(db,h['edition_id'])
    db.execute('DELETE FROM honours WHERE id=?',(hid,)); return {'id':hid,'deleted':True}


def pending(db,eid):
    return [r['id'] for r in db.execute("SELECT f.id FROM fixtures f LEFT JOIN results r ON r.fixture_id=f.id WHERE f.edition_id=? AND f.status='scheduled' AND r.id IS NULL",(eid,))]


def close(db,eid,body):
    e=one(db,'editions',eid)
    require(body.confirm,'Confirme explicitamente o campeão.',409)
    edition_open(db,eid)
    require(not pending(db,eid),'Há confrontos agendados sem resultado. Registre ou cancele antes de encerrar.',409)
    rows=statistics.standings(db,eid)['general']['rows']
    require(any(r['team_id']==body.team_id for r in rows),'Campeão deve estar inscrito na edição.')
    leaders=[r for r in rows if r['position']==1]
    if len(leaders)!=1 or leaders[0]['team_id']!=body.team_id or not leaders[0]['played']:
        require(bool(body.notes and body.notes.strip()),'Informe a justificativa para confirmar campeão sem líder isolado com jogos ou diferente do líder.')
    c=one(db,'competitions',e['competition_id'])
    h={'id':uuid4().hex,**Honour(team_id=body.team_id,competition_id=c['id'],edition_id=eid,competition_name=c['name'],season=e['season'],notes=body.notes,origin='confirmed',confirmed_at=stamp()).model_dump(mode='json')}
    matches=[old for old in titles(db) if same_title(h,old)]
    require(len(matches)<=1,'Há títulos históricos conflitantes; corrija antes de homologar.',409)
    if matches:
        old=matches[0]
        require(old['withdrawn'] or old['team_id']==h['team_id'],'Título histórico de outro campeão já existe; corrija-o explicitamente antes de encerrar.',409)
        h['id']=old['id']; h['notes']=body.notes if body.notes is not None else old['notes']
    return write(db,h,bool(matches))


def reopen(db,eid,body):
    one(db,'editions',eid)
    require(body.confirm,'Confirme a reabertura e retirada da homologação.',409)
    h=next((h for h in titles(db,edition_id=eid) if h['origin']=='confirmed' and not h['withdrawn']),None)
    require(h is not None,'Edição não está encerrada.',409)
    h.update(withdrawn=True,reopened_at=stamp())
    return write(db,h,True)


def validate_all(db):
    for h in titles(db):
        check_title(db,h)
        if h['origin']=='confirmed' and not h['withdrawn']:
            require(not pending(db,h['edition_id']),'Edição encerrada com confronto pendente.')


def locked_snapshot(db):
    """Protect existing closed editions during merge (replace is explicit)."""
    out={}
    for h in titles(db):
        if h['origin']!='confirmed' or h['withdrawn']: continue
        eid=h['edition_id']
        out[eid]={t:[r for r in all_data(db,t) if r.get('edition_id')==eid] for t in ('participations','competition_groups','fixtures','results')}
        out[eid]['edition']=one(db,'editions',eid)
        ids={p['id'] for p in out[eid]['participations']}
        out[eid]['moves']=[r for r in all_data(db,'group_moves') if r['participation_id'] in ids]
    return out
