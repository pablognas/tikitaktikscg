"""Motor de edição: nenhuma dependência do motor de partidas."""
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator
from typing import Literal
from .store import require, one, dump, load, RuleError

class Model(BaseModel):
    model_config=ConfigDict(extra='forbid', str_strip_whitespace=True)
class Referee(Model):
    name: str=Field(min_length=1)
    red: StrictInt=Field(ge=0,le=12)
    yellow: StrictInt=Field(ge=0,le=12)
    foul: StrictInt=Field(ge=0,le=12)
    @model_validator(mode='after')
    def thresholds(self):
        if not self.red<=self.yellow<=self.foul: raise ValueError('Vermelho ≤ Amarelo ≤ Falta.')
        return self

def create_referee(db,body):
    r=body.model_dump(mode='json'); r['id']=uuid4().hex
    db.execute('INSERT INTO referees VALUES(?,?)',(r['id'],dump(r))); return r

def update_referee(db,rid,patch):
    r=one(db,'referees',rid)
    require('id' not in patch,'ID do árbitro não pode ser alterado.')
    r=Referee.model_validate({**{k:v for k,v in r.items() if k!='id'},**patch}).model_dump(mode='json'); r['id']=rid
    db.execute('UPDATE referees SET data=? WHERE id=?',(dump(r),rid)); return r

class Condition(Model):
    energy: StrictInt=Field(ge=0); injury: StrictInt=Field(ge=0); risk: StrictInt=Field(ge=0,le=8)
    @model_validator(mode='after')
    def consistent(self):
        if (self.energy<8 and self.risk!=0) or (self.energy>=8 and self.risk==0): raise ValueError('Risco deve ser 0 abaixo de 8 Energias e 1–8 a partir de 8.')
        return self
class Lineup(Model):
    goalkeeper: str
    outfield: list[str]=Field(min_length=6,max_length=10)
    reserves: list[str]=Field(default_factory=list,max_length=5)
    @model_validator(mode='after')
    def distinct(self):
        ids=[self.goalkeeper,*self.outfield,*self.reserves]
        if len(ids)!=len(set(ids)): raise ValueError('Atleta repetido na escalação.')
        return self
class Team(Model):
    name: str=Field(min_length=1); country: str=Field(min_length=1)
    default_lineup: Lineup|None=None
class TeamPatch(Model):
    name: str|None=None; country: str|None=None
class Player(Model):
    name: str=Field(min_length=1)
    position: Literal['GOL','DEF','MEI','ATA']
    atk: StrictInt=Field(ge=0); ctrl: StrictInt=Field(ge=0); defense: StrictInt=Field(ge=0)
    ovr: StrictInt|None=Field(default=None,ge=0)
    nationality: str|None=None; printed_club: str|None=None; printed_country: str|None=None; card_ref: str|None=None
    penalty_shot: list[tuple[StrictInt,StrictInt]]|tuple[StrictInt,StrictInt]|None=None
    penalty_cover: list[tuple[StrictInt,StrictInt]]|None=None
    grid_rows: Literal[4,6]=4
    grid_cols: Literal[6,8]|None=None
    condition: Condition|None=None
    team_id: str|None=None
    @model_validator(mode='after')
    def grid(self):
        if self.grid_cols is None:
            self.grid_cols = 8 if self.grid_rows == 6 else 6
        if (self.grid_rows,self.grid_cols) not in ((4,6),(4,8),(6,8)):
            raise ValueError("Formato permitido: 4×6, 4×8 (legado) ou 6×8 (antigo).")
        # A coordenada única da v0.1 continua válida; novos mapas aceitam várias células.
        shots = [self.penalty_shot] if isinstance(self.penalty_shot, tuple) else self.penalty_shot
        if shots is not None:
            if not shots: raise ValueError('Mapa de cobrança vazio; use null se desconhecido.')
            if len(set(shots)) != len(shots): raise ValueError('Células repetidas no mapa de cobrança.')
        for r,c in (shots or [])+(self.penalty_cover or []):
            if not 1<=r<=self.grid_rows or not 1<=c<=self.grid_cols: raise ValueError('Coordenada de pênalti fora do grid.')
        return self
class Transfer(Model):
    to_team_id: str|None
    reason: str=Field(min_length=1)
    reference: str|None=None
    # Administrativo: não calcula nem aprova contrato/compensação.

def active_team(db,tid):
    return db.execute("SELECT 1 FROM matches WHERE status='playing' AND (home=? OR away=?)",(tid,tid)).fetchone() is not None

def unlocked(db,*team_ids):
    for tid in set(team_ids):
        if tid is not None: require(not active_team(db,tid),'Equipe em partida ativa; edição bloqueada.',409)

def roster(db,tid):
    one(db,'teams',tid)
    return [load(r['data']) for r in db.execute('SELECT data FROM players WHERE team_id=? ORDER BY id',(tid,))]

def validate_lineup(db,tid, lineup):
    ls=Lineup.model_validate(lineup).model_dump(mode='json'); p={x['id']:x for x in roster(db,tid)}
    for i in [ls['goalkeeper'],*ls['outfield'],*ls['reserves']]: require(i in p, f'Atleta {i} não pertence ao elenco.')
    # A função em campo é independente da posição impressa; redutores são do motor.
    return ls

def create_team(db,body):
    t=body.model_dump(mode='json'); require(t['default_lineup'] is None,'Cadastre o elenco antes da escalação.')
    t['id']=uuid4().hex; db.execute('INSERT INTO teams VALUES(?,?)',(t['id'],dump(t))); return t

def update_team(db,tid,body):
    t=one(db,'teams',tid); unlocked(db,tid); patch=body.model_dump(exclude_unset=True)
    for k,v in patch.items(): require(isinstance(v,str) and bool(v),f'{k} inválido.')
    t.update(patch); db.execute('UPDATE teams SET data=? WHERE id=?',(dump(t),tid)); return t

def set_lineup(db,tid,body):
    t=one(db,'teams',tid); unlocked(db,tid); t['default_lineup']=validate_lineup(db,tid,body.model_dump())
    db.execute('UPDATE teams SET data=? WHERE id=?',(dump(t),tid)); return t

def create_player(db,body):
    p=body.model_dump(mode='json'); tid=p['team_id']
    if tid is not None: one(db,'teams',tid); unlocked(db,tid)
    p['id']=uuid4().hex; db.execute('INSERT INTO players VALUES(?,?,?)',(p['id'],tid,dump(p))); return p

def update_player(db,pid,patch):
    p=one(db,'players',pid); unlocked(db,p['team_id']); require('team_id' not in patch and 'id' not in patch,'Use a operação de transferência para mudar o clube.')
    # Registros anteriores não tinham grid_cols; eram todos de oito colunas.
    p.setdefault('grid_cols',8)
    merged=Player.model_validate({**{k:v for k,v in p.items() if k!='id'},**patch}).model_dump(mode='json'); merged['id']=pid
    db.execute('UPDATE players SET data=? WHERE id=?',(dump(merged),pid)); return merged

def transfer(db,pid,body):
    p=one(db,'players',pid); src=p['team_id']; dest=body.to_team_id
    require(src!=dest,'Origem e destino iguais.'); unlocked(db,src,dest)
    if dest is not None: one(db,'teams',dest)
    invalidated=False
    if src is not None:
        t=one(db,'teams',src); ls=t['default_lineup']
        if ls and pid in [ls['goalkeeper'],*ls['outfield'],*ls['reserves']]:
            if pid in ls['reserves']: ls['reserves'].remove(pid)
            else: t['default_lineup']=None; invalidated=True
            db.execute('UPDATE teams SET data=? WHERE id=?',(dump(t),src))
    p['team_id']=dest; db.execute('UPDATE players SET team_id=?,data=? WHERE id=?',(dest,dump(p),pid))
    data={**body.model_dump(),'player_id':pid,'from_team_id':src,'default_lineup_invalidated':invalidated}
    cur=db.execute('INSERT INTO transfers(player_id,from_team,to_team,data) VALUES(?,?,?,?)',(pid,src,dest,dump(data)))
    return {'transfer_id':cur.lastrowid,**data,'player':p}
