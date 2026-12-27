"""Official manual results, independent of the match engine (Commit 04)."""
from datetime import date
from uuid import uuid4
from typing import Literal
from pydantic import Field, StrictInt, StrictBool, field_validator, model_validator
from .editor import Model
from .store import one, all_data, require, dump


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
    origin: Literal['manual'] = 'manual'
    match_id: None = None  # association with engine reserved for Commit 05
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


def save(db,body,rid=None):
    data={'id':rid or uuid4().hex,**body.model_dump(mode='json')}
    check_result(db,data)
    # Historical names survive athlete deletion. New selected IDs must exist; old snapshots may be retained.
    old=one(db,'results',rid) if rid else {}
    old_ids={ev['player_id'] for ev in [*old.get('events',[]),*lineup_players(old.get('lineups',{}))]}
    for ev in [*data['events'],*lineup_players(data['lineups'])]:
        if ev['player_id'] is not None and ev['player_id'] not in old_ids:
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
    return save(db,Result.model_validate({**{k:v for k,v in old.items() if k!='id'},**patch}),rid)


def delete(db,rid,confirm):
    one(db,'results',rid)
    require(confirm,'Confirme a exclusão do resultado.',409)
    db.execute('DELETE FROM results WHERE id=?',(rid,))
    return {'id':rid,'deleted':True}
