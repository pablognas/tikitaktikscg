"""Motor de edição: nenhuma dependência do motor de partidas."""
from uuid import uuid4
from unicodedata import normalize, combining
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator
from typing import Literal
from .store import require, one, dump, load, RuleError

class Model(BaseModel):
    model_config=ConfigDict(extra='forbid', str_strip_whitespace=True)
class Referee(Model):
    name: str=Field(min_length=1)
    nationality: str|None=Field(default=None,min_length=1)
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

class Coach(Model):
    name: str=Field(min_length=1)
    nationality: str=Field(min_length=1)
    favorite_formation: str=Field(min_length=1)
    morale: StrictInt
    team_id: str|None=None

COACH_PLAYER_PREFIX = 'coach:'


def coach_player_id(cid): return COACH_PLAYER_PREFIX + cid


def is_coach_player(pid): return pid.startswith(COACH_PLAYER_PREFIX)


def coach_player(db,cid):
    row=db.execute('SELECT data FROM players WHERE id=?',(coach_player_id(cid),)).fetchone()
    return load(row['data']) if row else None


class CoachPlayer(Model):
    position: Literal['GOL','DEF','MEI','ATA']='MEI'


def enable_coach_player(db,cid,body):
    c=one(db,'coaches',cid); tid=c['team_id']; unlocked(db,tid)
    require(tid is not None,'Vincule o treinador a um clube antes de habilitá-lo como jogador.')
    p=coach_player(db,cid)
    if p:
        p['position']=body.position
        db.execute('UPDATE players SET data=? WHERE id=?',(dump(p),p['id']))
    else:
        p=Player(name=c['name'],nationality=c['nationality'],team_id=tid,position=body.position,atk=0,ctrl=0,defense=0,ovr=0).model_dump(mode='json')
        p['id']=coach_player_id(cid)
        db.execute('INSERT INTO players VALUES(?,?,?)',(p['id'],tid,dump(p)))
    return p


def disable_coach_player(db,cid):
    one(db,'coaches',cid)
    p=coach_player(db,cid)
    require(p is not None,'Treinador não habilitado como jogador.',404)
    return delete_player(db,p['id'],allow_coach=True)


def validate_coach_player_card(p):
    if is_coach_player(p['id']):
        require(all(p.get(k)==0 for k in ('atk','ctrl','defense','ovr')) and all(p.get(k) is None for k in ('penalty_shot','penalty_cover','printed_club','printed_country','card_ref','contract_until')),'Ficha de treinador-jogador deve ter atributos zero e nenhum mapa, carta ou contrato de jogador.')


def check_coach_players(db):
    for row in db.execute("SELECT data FROM players WHERE id LIKE 'coach:%'"):
        p=load(row['data']); validate_coach_player_card(p)
        row=db.execute('SELECT data FROM coaches WHERE id=?',(p['id'][len(COACH_PLAYER_PREFIX):],)).fetchone()
        require(row is not None,'Ficha de treinador-jogador sem treinador correspondente.')
        c=load(row['data'])
        require(all(p[k]==c[k] for k in ('name','nationality','team_id')),'Ficha de treinador-jogador divergente do cadastro do treinador.')


def save_coach(db, body, cid=None):
    coach=body.model_dump(mode='json')
    if coach['team_id'] is not None: one(db,'teams',coach['team_id'])
    if cid is None:
        coach['id']=uuid4().hex
        db.execute('INSERT INTO coaches VALUES(?,?,?)',(coach['id'],coach['team_id'],dump(coach)))
    else:
        old=one(db,'coaches',cid); coach['id']=cid
        p=coach_player(db,cid)
        if p:
            unlocked(db,old['team_id'],coach['team_id'])
            if p['team_id']!=coach['team_id']:
                p=transfer(db,p['id'],Transfer(to_team_id=coach['team_id'],reason='Mudança de clube do treinador'),allow_coach=True)['player']
                clear_player_drafts(db,p['id'])
            p.update(name=coach['name'],nationality=coach['nationality'])
            db.execute('UPDATE players SET data=? WHERE id=?',(dump(p),p['id']))
        db.execute('UPDATE coaches SET team_id=?,data=? WHERE id=?',(coach['team_id'],dump(coach),cid))
    return coach

def update_coach(db,cid,patch):
    old=one(db,'coaches',cid)
    require('id' not in patch,'ID do treinador não pode ser alterado.')
    return save_coach(db,Coach.model_validate({**{k:v for k,v in old.items() if k!='id'},**patch}),cid)

def delete_coach(db,cid):
    one(db,'coaches',cid)
    if coach_player(db,cid): disable_coach_player(db,cid)
    db.execute('DELETE FROM coaches WHERE id=?',(cid,))
    return {'deleted':cid}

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
class ClubProfile(Model):
    # Monetary unit is XL; integer hundredths, unknown is null.
    colors: list[str] = Field(default_factory=list, max_length=6)
    stadium: str | None = Field(default=None, min_length=1, max_length=200)
    cash_cents: StrictInt | None = Field(default=None, ge=-9007199254740991, le=9007199254740991)
    @field_validator('colors')
    @classmethod
    def valid_colors(cls, values):
        import re
        if any(not re.fullmatch(r'#[0-9a-fA-F]{6}', v) for v in values):
            raise ValueError('Use cores no formato #RRGGBB.')
        values=[v.upper() for v in values]
        if len(set(values))!=len(values): raise ValueError('Cores repetidas.')
        return values

class Team(ClubProfile):
    name: str=Field(min_length=1); country: str=Field(min_length=1)
    default_lineup: Lineup|None=None
class TeamPatch(ClubProfile):
    name: str|None=None; country: str|None=None
class Player(Model):
    name: str=Field(min_length=1)
    position: Literal['GOL','DEF','MEI','ATA']
    atk: StrictInt=Field(ge=0); ctrl: StrictInt=Field(ge=0); defense: StrictInt=Field(ge=0)
    ovr: StrictInt|None=Field(default=None,ge=0)
    contract_until: StrictInt|None=Field(default=None,ge=1,le=9999)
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
    contract_until: StrictInt|None=Field(default=None,ge=1,le=9999)
    # Administrativo: não calcula nem aprova contrato/compensação.

def active_team(db,tid):
    return db.execute("SELECT 1 FROM matches WHERE status='playing' AND (home=? OR away=?)",(tid,tid)).fetchone() is not None

def unlocked(db,*team_ids):
    for tid in set(team_ids):
        if tid is not None: require(not active_team(db,tid),'Equipe em partida ativa; edição bloqueada.',409)

POSITION_ORDER = {pos: i for i, pos in enumerate(('GOL', 'DEF', 'MEI', 'ATA'))}

def player_sort_key(player):
    """Ordem de exibição: posição impressa, nome sem distinção de acentos/caixa, ID."""
    name = str(player.get('name', '')).casefold()
    alphabetical = ''.join(c for c in normalize('NFD', name) if not combining(c))
    return (POSITION_ORDER.get(player.get('position'), len(POSITION_ORDER)), alphabetical, name, player['id'])

def country_key(value):
    """Compare country labels without case or surrounding whitespace differences."""
    return normalize('NFC', (value or '').strip()).lower()


def matches_player_origins(player, nationality=None, printed_country=None, origin_operator='and'):
    checks = []
    for field, selected in (('nationality', nationality), ('printed_country', printed_country)):
        key = country_key(selected)
        if key:
            checks.append(country_key(player.get(field)) == key)
    # An unselected criterion never participates in the OR expression.
    return not checks or (any(checks) if origin_operator == 'or' else all(checks))


def sorted_players(players, sort_by=None, group_position=True):
    def key(p):
        pos,*name=player_sort_key(p)
        value=p.get(sort_by) if sort_by else None
        attribute=(value is None,-value if value is not None else 0) if sort_by else ()
        return ((pos,) if group_position else ()) + attribute + tuple(name)
    return sorted(players,key=key)

def roster(db,tid):
    one(db,'teams',tid)
    return sorted_players(load(r['data']) for r in db.execute('SELECT data FROM players WHERE team_id=?',(tid,)))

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
    for k in ('name','country'):
        if k in patch: require(isinstance(patch[k],str) and bool(patch[k]),f'{k} inválido.')
    t.update(patch); db.execute('UPDATE teams SET data=? WHERE id=?',(dump(t),tid)); return t

def set_lineup(db,tid,body):
    t=one(db,'teams',tid); unlocked(db,tid); t['default_lineup']=validate_lineup(db,tid,body.model_dump())
    db.execute('UPDATE teams SET data=? WHERE id=?',(dump(t),tid)); return t

def create_player(db,body):
    p=body.model_dump(mode='json'); tid=p['team_id']
    if tid is not None: one(db,'teams',tid); unlocked(db,tid)
    p['id']=uuid4().hex; db.execute('INSERT INTO players VALUES(?,?,?)',(p['id'],tid,dump(p))); return p

def update_player(db,pid,patch):
    if is_coach_player(pid): require(set(patch)<= {'condition'},'Edite os dados do treinador na sua home; somente a condição física é editável aqui.')
    p=one(db,'players',pid); unlocked(db,p['team_id']); require('team_id' not in patch and 'id' not in patch,'Use a operação de transferência para mudar o clube.')
    # Registros anteriores não tinham grid_cols; eram todos de oito colunas.
    p.setdefault('grid_cols',8)
    merged=Player.model_validate({**{k:v for k,v in p.items() if k!='id'},**patch}).model_dump(mode='json'); merged['id']=pid
    db.execute('UPDATE players SET data=? WHERE id=?',(dump(merged),pid)); return merged

def transfer(db,pid,body,allow_coach=False):
    require(allow_coach or not is_coach_player(pid),'Altere o clube no cadastro do treinador.')
    p=one(db,'players',pid); src=p['team_id']; dest=body.to_team_id
    require(src!=dest,'Origem e destino iguais.'); unlocked(db,src,dest)
    if dest is not None: one(db,'teams',dest)
    else: require(body.contract_until is None,'Agente livre não recebe novo contrato na transferência.')
    invalidated=False
    if src is not None:
        t=one(db,'teams',src); ls=t['default_lineup']
        if ls and pid in [ls['goalkeeper'],*ls['outfield'],*ls['reserves']]:
            if pid in ls['reserves']: ls['reserves'].remove(pid)
            else: t['default_lineup']=None; invalidated=True
            db.execute('UPDATE teams SET data=? WHERE id=?',(dump(t),src))
    p['team_id']=dest; p['contract_until']=body.contract_until if dest is not None else None; db.execute('UPDATE players SET team_id=?,data=? WHERE id=?',(dest,dump(p),pid))
    data={**body.model_dump(),'player_id':pid,'from_team_id':src,'default_lineup_invalidated':invalidated}
    cur=db.execute('INSERT INTO transfers(player_id,from_team,to_team,data) VALUES(?,?,?,?)',(pid,src,dest,dump(data)))
    return {'transfer_id':cur.lastrowid,**data,'player':p}


def without_player(lineup,pid):
    """Return (new lineup, affected). Never persist an invalid lineup."""
    if not lineup: return lineup,False
    if pid==lineup['goalkeeper']: return None,True
    if pid in lineup['outfield']:
        if len(lineup['outfield'])==6: return None,True
        lineup['outfield'].remove(pid); return lineup,True
    if pid in lineup['reserves']:
        lineup['reserves'].remove(pid); return lineup,True
    return lineup,False

def delete_player(db,pid,allow_coach=False):
    require(allow_coach or not is_coach_player(pid),'Desabilite a função de jogador na home do treinador.')
    p=one(db,'players',pid)
    # Preserve the existing administrative lock for participating clubs.
    unlocked(db,p['team_id'])
    for row in db.execute("SELECT data FROM matches WHERE status='playing'"):
        require(pid not in load(row['data']).get('players',{}),'Jogador relacionado para uma partida em andamento; exclusão bloqueada.',409)
    lineup_affected=False; lineup_invalidated=False
    if p['team_id'] is not None:
        t=one(db,'teams',p['team_id'])
        t['default_lineup'],lineup_affected=without_player(t['default_lineup'],pid)
        if lineup_affected:
            lineup_invalidated=t['default_lineup'] is None
            db.execute('UPDATE teams SET data=? WHERE id=?',(dump(t),t['id']))
    drafts=clear_player_drafts(db,pid)
    # Preserve transfer history without retaining the player record. The name
    # is a historical label, not a new cadastro or free-agent entry.
    for row in db.execute('SELECT id,data FROM transfers WHERE player_id=?',(pid,)).fetchall():
        d=load(row['data']); d['player_name']=p['name']; d['player_deleted']=True
        db.execute('UPDATE transfers SET data=? WHERE id=?',(dump(d),row['id']))
    db.execute('DELETE FROM players WHERE id=?',(pid,))
    return {'id':pid,'deleted':True,'default_lineup_affected':lineup_affected,
            'default_lineup_invalidated':lineup_invalidated,'updated_drafts':drafts}


def clear_player_drafts(db,pid):
    # Drafts are editable, not historical snapshots. Reconcile any references
    # (including drafts made before a transfer), and invalidate stale UI versions.
    drafts=[]
    for row in db.execute("SELECT id,data,version FROM matches WHERE status='draft'").fetchall():
        m=load(row['data']); changed=False
        for prep in m['preparation'].values():
            prep['lineup'],affected=without_player(prep['lineup'],pid)
            if affected:
                changed=True
                if prep['lineup'] is None: prep['conditions']={}
            if pid in prep['conditions']:
                del prep['conditions'][pid]; changed=True
        if changed:
            db.execute('UPDATE matches SET data=?,version=? WHERE id=?',(dump(m),row['version']+1,row['id']))
            drafts.append(row['id'])
    return drafts
