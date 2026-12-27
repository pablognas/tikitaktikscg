"""Common sporting history; explicit fixture association and engine snapshots (Commit 05)."""
from datetime import date
from uuid import uuid4, uuid5, NAMESPACE_URL
from typing import Literal
from pydantic import Field, StrictInt, StrictBool, field_validator, model_validator
from .editor import Model
from .store import one, all_data, require, dump, load
from . import report


class Score(Model):
    home: StrictInt = Field(ge=0)
    away: StrictInt = Field(ge=0)


class Cards(Model):
    home: StrictInt | None = Field(default=None, ge=0)
    away: StrictInt | None = Field(default=None, ge=0)


class Event(Model):
    # Side of the player, including for an own goal; the other side receives the goal.
    side: Literal['home','away']
    type: Literal['goal','own_goal','yellow_card','red_card','warning']
    player_id: str | None = Field(default=None, min_length=1)
    player_name: str = Field(min_length=1)
    minute: StrictInt | None = Field(default=None, ge=0)
    notes: str | None = None


class LineupPlayer(Model):
    player_id: str | None = Field(default=None, min_length=1)
    player_name: str = Field(min_length=1)


class HistoricalLineup(Model):
    # None = unknown; [] = explicitly known empty. Lists can be partial.
    starters: list[LineupPlayer] | None = None
    reserves: list[LineupPlayer] | None = None


class HistoricalLineups(Model):
    home: HistoricalLineup = Field(default_factory=HistoricalLineup)
    away: HistoricalLineup = Field(default_factory=HistoricalLineup)


def lineup_players(lineups):
    for side in ('home','away'):
        for role in ('starters','reserves'):
            yield from lineups.get(side, {}).get(role) or []


class Result(Model):
    fixture_id: str | None = Field(default=None,min_length=1)
    edition_id: str | None = Field(default=None,min_length=1)
    home_team_id: str = Field(min_length=1)
    away_team_id: str = Field(min_length=1)
    origin: Literal['manual','played'] = 'manual'
    match_id: str | None = Field(default=None,min_length=1)
    competition_name: str | None = Field(default=None,min_length=1)
    season: str | None = Field(default=None,min_length=1)
    week: StrictInt | None = Field(default=None,ge=1)
    date: str | None = None
    sport_order: StrictInt | None = Field(default=None,ge=1)
    official_score: Score
    field_score: Score | None = None
    regulation_score: Score | None = None
    shootout_score: Score | None = None
    wo: StrictBool = False
    yellow_cards: Cards = Field(default_factory=Cards)
    red_cards: Cards = Field(default_factory=Cards)
    events: list[Event] = Field(default_factory=list)
    lineups: HistoricalLineups = Field(default_factory=HistoricalLineups)
    stadium: str | None = None
    referee: str | None = None
    notes: str | None = None

    @field_validator('date')
    @classmethod
    def valid_date(cls,v):
        if v is not None and date.fromisoformat(v).isoformat()!=v:
            raise ValueError('Use a data no formato AAAA-MM-DD.')
        return v

    @model_validator(mode='after')
    def consistent(self):
        require(self.home_team_id!=self.away_team_id,'Mandante e visitante devem ser distintos.')
        require(self.match_id is None or self.origin=='played','Resultado manual não pode referenciar o motor.')
        field=self.field_score or (None if self.wo else self.official_score)
        if not self.wo and self.field_score is not None:
            require(self.field_score==self.official_score,'Sem WO, placar em campo deve coincidir com o oficial.')
        if self.regulation_score is not None and field is not None:
            require(all(getattr(self.regulation_score,s)<=getattr(field,s) for s in ('home','away')),'Placar regulamentar superior ao de campo.')
        if self.shootout_score is not None:
            require(field is not None and field.home==field.away and self.shootout_score.home!=self.shootout_score.away,'Disputa de pênaltis exige empate em campo e vencedor na disputa.')
        for side in ('home','away'):
            goals=sum((e.type=='goal' and e.side==side) or (e.type=='own_goal' and e.side!=side) for e in self.events)
            require(field is None or goals<=getattr(field,side),'Gols identificados excedem o placar em campo.')
            for kind,totals in [('yellow_card',self.yellow_cards),('red_card',self.red_cards)]:
                total=getattr(totals,side)
                require(total is None or sum(e.type==kind and e.side==side for e in self.events)<=total,'Cartões identificados excedem o total informado.')
        ids=set()
        for side in ('home','away'):
            names=set()
            lineup=getattr(self.lineups,side)
            for role in ('starters','reserves'):
                for player in getattr(lineup,role) or []:
                    if player.player_id is not None:
                        require(player.player_id not in ids,'Jogador cadastrado repetido nas escalações.')
                        ids.add(player.player_id)
                    else:
                        name=player.player_name.casefold()
                        require(name not in names,'Nome livre repetido na escalação da mesma equipe; use IDs distintos para homônimos.')
                        names.add(name)
        return self


def check_result(db,r):
    for side in ('home','away'):
        one(db,'teams',r[side+'_team_id'])
    if r['edition_id'] is not None:
        one(db,'editions',r['edition_id'])
        for side in ('home','away'):
            require(db.execute('SELECT 1 FROM participations WHERE edition_id=? AND team_id=?',(r['edition_id'],r[side+'_team_id'])).fetchone(),'Clubes devem estar inscritos na edição.')
    if r['fixture_id'] is not None:
        f=one(db,'fixtures',r['fixture_id'])
        require(f['status']=='scheduled','Confronto cancelado não admite resultado.',409)
        require(all(r[k]==f[k] for k in ('edition_id','home_team_id','away_team_id')),'Resultado incompatível com os clubes ou edição do confronto.')


def chronology(r):
    # No insertion timestamps: explicit order prevails within season; unknown placement last.
    season=r['season'] or (r['date'][:4] if r['date'] else None)
    sk=(0,int(season)) if season and season.isascii() and season.isdecimal() else (1,(season or '').casefold())
    if r['sport_order'] is not None: pos=(0,r['sport_order'],'')
    elif r['week'] is not None: pos=(1,r['week'],r['date'] or '')
    elif r['date']: pos=(2,0,r['date'])
    else: pos=(3,0,'')
    return (season is None,sk,*pos,r['id'])


def results(db, edition_id=None, team_id=None, fixture_id=None):
    if edition_id is not None: one(db,'editions',edition_id)
    if team_id is not None: one(db,'teams',team_id)
    if fixture_id is not None: one(db,'fixtures',fixture_id)
    rows=all_data(db,'results')
    return sorted((r for r in rows if (edition_id is None or r['edition_id']==edition_id) and (team_id is None or team_id in (r['home_team_id'],r['away_team_id'])) and (fixture_id is None or r['fixture_id']==fixture_id)),key=chronology)


def save(db,body,rid=None,*,snapshot=False,new_id=None):
    data={'id':rid or new_id or uuid4().hex,**body.model_dump(mode='json')}
    check_result(db,data)
    if data['fixture_id']:
        current=fixture_match(db,data['fixture_id'])
        require(current is None or current['id']==data['match_id'],'Confronto reservado por partida do motor.',409)
    # Historical names survive athlete deletion. New selected IDs must exist; old snapshots may be retained.
    old=one(db,'results',rid) if rid else {}
    old_ids={ev['player_id'] for ev in [*old.get('events',[]),*lineup_players(old.get('lineups',{}))]}
    for ev in [*data['events'],*lineup_players(data['lineups'])]:
        if not snapshot and ev['player_id'] is not None and ev['player_id'] not in old_ids:
            one(db,'players',ev['player_id'])
    if data['edition_id'] is not None and data['season'] is None:
        data['season']=one(db,'editions',data['edition_id'])['season']
    require(not db.execute('SELECT 1 FROM results WHERE fixture_id=? AND id<>?',(data['fixture_id'],data['id'])).fetchone(),'O confronto já possui resultado oficial.',409)
    if rid:
        db.execute('UPDATE results SET fixture_id=?,edition_id=?,home_team_id=?,away_team_id=?,data=? WHERE id=?',(data['fixture_id'],data['edition_id'],data['home_team_id'],data['away_team_id'],dump(data),rid))
    else:
        db.execute('INSERT INTO results VALUES (?,?,?,?,?,?)',(data['id'],data['fixture_id'],data['edition_id'],data['home_team_id'],data['away_team_id'],dump(data)))
    return data


def patch(db,rid,patch,confirm):
    old=one(db,'results',rid)
    require(confirm,'Confirme a correção do resultado.',409)
    require('fixture_id' not in patch or patch['fixture_id']==old['fixture_id'],'Vínculo com confronto é imutável; exclua e registre novamente se necessário.')
    for key in ('origin','match_id'):
        require(key not in patch or patch[key]==old[key],'Origem e vínculo com motor são imutáveis.',409)
    if old['match_id']:
        require(all(k not in patch or patch[k]==old[k] for k in ('home_team_id','away_team_id','edition_id')),'Clubes e edição da partida vinculada são imutáveis.',409)
    return save(db,Result.model_validate({**{k:v for k,v in old.items() if k!='id'},**patch}),rid)


def delete(db,rid,confirm):
    old=one(db,'results',rid)
    require(not old['match_id'],'Exclua primeiro a partida do motor; o resultado histórico será preservado.',409)
    require(confirm,'Confirme a exclusão do resultado.',409)
    db.execute('DELETE FROM results WHERE id=?',(rid,))
    return {'id':rid,'deleted':True}


# Commit 05 — associação por IDs, nunca por nome, data ou placar.
def fixture_match(db,fid):
    row=db.execute("SELECT id,data FROM matches WHERE json_extract(data,'$.fixture_id')=? AND status!='cancelled'",(fid,)).fetchone()
    return {'id':row['id'],**load(row['data'])} if row else None


def match_result(db,mid):
    row=db.execute("SELECT data FROM results WHERE json_extract(data,'$.match_id')=?",(mid,)).fetchone()
    return load(row['data']) if row else None


def available_fixture(db,fid,home,away,mid=None):
    f=one(db,'fixtures',fid)
    require(f['status']=='scheduled','Confronto cancelado.',409)
    require((home,away)==(f['home_team_id'],f['away_team_id']),'Mandos incompatíveis com o confronto.')
    current=fixture_match(db,fid)
    require(current is None or current['id']==mid,'Confronto já reservado por outra partida.',409)
    return f


def fixture_metadata(db,f):
    e=one(db,'editions',f['edition_id'])
    return {'fixture_id':f['id'],'edition_id':e['id'],'season':e['season'],'competition_name':one(db,'competitions',e['competition_id'])['name'],'week':f['week'],'date':f['date']}


def snapshot_result(db,mid,state):
    require(state['status']=='finished','Somente partidas encerradas geram resultados.',409)
    existing=match_result(db,mid)
    if existing: return existing
    events=[]; players=state.get('initial_players') or state.get('players',{})
    for ev in state.get('events',[]):
        if ev['type'] not in ('goal','yellow_card','red_card','warning'): continue
        pid=ev['player']; p=players.get(pid) or state.get('players',{}).get(pid)
        require(p is not None,'Evento do motor sem identificação histórica.')
        events.append({'side':ev['side'],'type':ev['type'],'player_id':pid,'player_name':p['name'],'minute':ev['minute'],'notes':('Vermelho direto' if ev.get('direct') else 'Segundo amarelo') if ev['type']=='red_card' and 'direct' in ev else None})
    cards={kind:{side:sum(e['type']==kind and e['side']==side for e in events) for side in ('home','away')} for kind in ('yellow_card','red_card')}
    lineups={}
    for side,ls in (report.initial_lineups(state) or {}).items():
        def entries(ps): return [{'player_id':p['id'],'player_name':p['name']} for p in ps]
        lineups[side]={'starters':entries([ls['goalkeeper'],*ls['outfield']]),'reserves':entries(ls['reserves'])}
    data={'origin':'played','match_id':mid,'home_team_id':state['home'],'away_team_id':state['away'],'competition_name':(state.get('competition') or None),'official_score':state['official_score'],'field_score':state['score'],'regulation_score':state.get('regulation_score'),'shootout_score':state.get('shootout',{}).get('score'),'wo':any(e['type']=='wo' for e in state.get('events',[])),'yellow_cards':cards['yellow_card'],'red_cards':cards['red_card'],'events':events,'lineups':lineups,'referee':state.get('referee',{}).get('name')}
    if state.get('fixture_id'):
        f=available_fixture(db,state['fixture_id'],state['home'],state['away'],mid)
        data.update(fixture_metadata(db,f))
    # Stable ID makes independent legacy migration and merge idempotent.
    rid=uuid5(NAMESPACE_URL,'tiki-taktiks:match-result:'+mid).hex
    require(not db.execute('SELECT 1 FROM results WHERE id=?',(rid,)).fetchone(),'ID histórico já utilizado.',409)
    return save(db,Result.model_validate(data),snapshot=True,new_id=rid)


def backfill(db):
    generated=0
    for row in db.execute("SELECT id,data FROM matches WHERE status='finished'").fetchall():
        s=load(row['data'])
        if not match_result(db,row['id']):
            require(not s.get('fixture_id'),'Partida vinculada encerrada sem resultado oficial.')
            snapshot_result(db,row['id'],s)
            generated+=1
    return generated


def link(db,mid,fid,confirm=False):
    row=db.execute('SELECT data,version FROM matches WHERE id=?',(mid,)).fetchone()
    require(row is not None,'Partida inexistente.',404)
    s=load(row['data']); require(s['status']=='finished','Somente partidas encerradas podem ser vinculadas.',409)
    require(s.get('fixture_id') in (None,fid),'Partida já vinculada a outro confronto.',409)
    f=available_fixture(db,fid,s['home'],s['away'],mid)
    r=match_result(db,mid) or snapshot_result(db,mid,s)
    if s.get('fixture_id')==fid and r['fixture_id']==fid: return r
    require(r['fixture_id'] is None and r['edition_id'] in (None,f['edition_id']),'Resultado pertence a outra edição ou confronto.',409)
    conflict=db.execute('SELECT data FROM results WHERE fixture_id=?',(fid,)).fetchone()
    if conflict:
        other=load(conflict['data'])
        require(other['origin']=='manual' and other['match_id'] is None and confirm,'Confronto já tem resultado; substituição manual exige confirmação.',409)
        db.execute('DELETE FROM results WHERE id=?',(other['id'],))
    s['fixture_id']=fid
    db.execute('UPDATE matches SET data=?,version=? WHERE id=?',(dump(s),row['version']+1,mid))
    return save(db,Result.model_validate({**{k:v for k,v in r.items() if k!='id'},**fixture_metadata(db,f)}),r['id'],snapshot=True)


def detach_on_delete(db,mid):
    r=match_result(db,mid)
    if r:
        r['match_id']=None
        db.execute('UPDATE results SET data=? WHERE id=?',(dump(r),r['id']))


def check_links(db):
    for row in db.execute('SELECT id,data FROM matches'):
        mid=row['id']; s=load(row['data']); fid=s.get('fixture_id'); r=match_result(db,mid)
        if fid:
            require(db.execute('SELECT 1 FROM fixtures WHERE id=?',(fid,)).fetchone(),'Partida referencia confronto inexistente.')
            available_fixture(db,fid,s['home'],s['away'],mid)
            require(s['status']!='cancelled','Partida cancelada não pode reservar confronto.')
            if s['status']!='finished':
                require(not db.execute('SELECT 1 FROM results WHERE fixture_id=?',(fid,)).fetchone(),'Confronto ativo já possui resultado.')
        require((r is not None)==(s['status']=='finished'),'Resultado do motor incompatível com estado da partida.')
        if r:
            require(r['fixture_id']==fid and (r['home_team_id'],r['away_team_id'])==(s['home'],s['away']) and (fid is not None or r['edition_id'] is None),'Resultado incompatível com partida do motor.')
    for r in all_data(db,'results'):
        if r['match_id']:
            require(db.execute('SELECT 1 FROM matches WHERE id=?',(r['match_id'],)).fetchone(),'Resultado referencia partida inexistente.')
