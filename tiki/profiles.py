"""Read-only club and career views over the single official result history."""
from collections import defaultdict
from . import editor, history, statistics, honours, competitions
from .store import all_data, one, require

SIDES=('home','away')
FIELDS=('appearances','wins','draws','losses','starts','reserve_listings','used_reserves','unconfirmed_reserve_games','goals','own_goals','yellow_cards','red_cards','warnings','keeper_games','goals_conceded')

def historical_key(name):
    return 'name:'+name.strip().casefold() if name and name.strip() else 'none'

class Context:
    def __init__(self, db):
        self.teams={r['id']:r for r in all_data(db,'teams')}
        self.players={r['id']:r for r in all_data(db,'players')}
        self.editions={r['id']:r for r in all_data(db,'editions')}
        self.comps={r['id']:r for r in all_data(db,'competitions')}
        self.fixtures={r['id']:r for r in all_data(db,'fixtures')}
        self.labels={'id:'+k:v['name'] for k,v in self.comps.items()}
        self.labels['none']='Sem competição identificada'
        self.results=[]
        for r in history.results(db):
            f=self.fixtures.get(r['fixture_id']); e=self.editions.get(r['edition_id'])
            if f and all(r[k] is None for k in ('sport_order','week','date')):
                r.update(week=f['week'],date=f['date'])
            if e and not r['season']: r['season']=e['season']
            r['competition_key']=self.key(e['competition_id'] if e else None,r['competition_name'])
            self.results.append(r)
        self.results.sort(key=history.chronology)
    def key(self,cid,name):
        if cid: return 'id:'+cid
        k=historical_key(name)
        if k!='none': self.labels.setdefault(k,name.strip()+' (nome histórico)')
        return k
    def options(self,keys):
        return sorted([{'value':k,'label':self.labels[k]} for k in set(keys)],key=lambda x:(x['label'].casefold(),x['value']))
    def matches(self,r,competition): return competition is None or r['competition_key']==competition
    def result_summary(self,r,side):
        other='away' if side=='home' else 'home'; gf=r['official_score'][side]; ga=r['official_score'][other]
        return {'id':r['id'],'edition_id':r['edition_id'],'competition_key':r['competition_key'],'competition_name':self.labels[r['competition_key']], 'season':r['season'],'week':r['week'],'date':r['date'],'sport_order':r['sport_order'],'home_team_id':r['home_team_id'],'away_team_id':r['away_team_id'],'team_id':r[side+'_team_id'],'opponent_id':r[other+'_team_id'],'side':side,'goals_for':gf,'goals_against':ga,'outcome':statistics.outcome(gf,ga),'wo':r['wo'],'shootout_score':r['shootout_score']}


def player_key(p):
    return ('id',p['player_id']) if p.get('player_id') else ('name',p['player_name'].strip().casefold())


def individual_game(r,side):
    """One row per ID (or explicitly unlinked name bucket) on one side of a match.
    Cards on the bench do not prove an appearance. A reserve listing alone does not count.
    """
    rows={}; lineup=r['lineups'][side]; perf=(r.get('performance') or {}).get(side,{})
    # An administrative WO without a known field score need not have been played.
    played_on_field=not r['wo'] or r['field_score'] is not None
    def get(p):
        k=player_key(p)
        if k not in rows:
            rows[k]={'player_id':p.get('player_id'),'player_name':p['player_name'],**dict.fromkeys(FIELDS,0)}
        return rows[k]
    for p in lineup['starters'] or []:
        row=get(p)
        if played_on_field: row['starts']=row['appearances']=1
    for p in lineup['reserves'] or []: get(p)['reserve_listings']=1
    for p in perf.get('used') or []: get(p)['appearances']=1
    for p in perf.get('keepers') or []:
        row=get(p); row['appearances']=row['keeper_games']=1; row['goals_conceded']=p['goals_conceded']
    for ev in r['events']:
        if ev['side']!=side: continue
        row=get(ev); kind=ev['type']; key={'goal':'goals','own_goal':'own_goals','yellow_card':'yellow_cards','red_card':'red_cards','warning':'warnings'}[kind]
        row[key]+=1
        if kind in ('goal','own_goal'): row['appearances']=1
    for row in rows.values():
        row['used_reserves']=int(bool(row['reserve_listings'] and row['appearances']))
        row['unconfirmed_reserve_games']=int(bool(row['reserve_listings'] and not row['appearances']))
        if row['appearances']:
            other='away' if side=='home' else 'home'
            row[{'V':'wins','E':'draws','D':'losses'}[statistics.outcome(r['official_score'][side],r['official_score'][other])]]=1
    return rows


def totals(rows):
    result={k:sum(r[k] for r in rows) for k in FIELDS}
    if not result['keeper_games']: result['goals_conceded']=None
    return result


def club_home(db,tid,competition=None):
    ctx=Context(db); team=one(db,'teams',tid)
    all_games=[r for r in ctx.results if tid in (r['home_team_id'],r['away_team_id'])]
    all_titles=[h for h in honours.titles(db,tid) if not h['withdrawn']]
    title_pairs=[(h,ctx.key(h['competition_id'] or ctx.editions.get(h['edition_id'],{}).get('competition_id'),h['competition_name'])) for h in all_titles]
    parts=[p for p in all_data(db,'participations') if p['team_id']==tid]
    keys=[r['competition_key'] for r in all_games]+[k for _,k in title_pairs]+['id:'+ctx.editions[p['edition_id']]['competition_id'] for p in parts]
    require(competition is None or competition in keys,'Filtro de competição indisponível para este clube.')
    selected=[r for r in all_games if ctx.matches(r,competition)]
    collective=dict.fromkeys(('played','wins','draws','losses','goals_for','goals_against','goal_difference','yellow_cards','red_cards','yellow_cards_complete_games','red_cards_complete_games','clean_sheets'),0)
    individual=defaultdict(list); games=[]; summaries=[]
    coverage=dict.fromkeys(('starter_lists','reserve_usage_lists','goalkeeper_lists','goal_events_complete_games','yellow_events_complete_games','red_events_complete_games'),0)
    for r in selected:
        side='home' if r['home_team_id']==tid else 'away'; other='away' if side=='home' else 'home'; m=ctx.result_summary(r,side); summaries.append(m)
        gf,ga=m['goals_for'],m['goals_against']; v=m['outcome']; collective['played']+=1; collective[{'V':'wins','E':'draws','D':'losses'}[v]]+=1
        collective['goals_for']+=gf; collective['goals_against']+=ga; collective['goal_difference']+=gf-ga; collective['clean_sheets']+=int(ga==0)
        games.append((r,v)); perf=(r.get('performance') or {}).get(side,{})
        coverage['starter_lists']+=int(r['lineups'][side]['starters'] is not None); coverage['reserve_usage_lists']+=int(perf.get('used') is not None)
        coverage['goalkeeper_lists']+=int(perf.get('keepers') is not None)
        field=r['field_score'] or (None if r['wo'] else r['official_score'])
        n_goals=sum((e['side']==side and e['type']=='goal') or (e['side']==other and e['type']=='own_goal') for e in r['events'])
        coverage['goal_events_complete_games']+=int(field is not None and n_goals==field[side])
        for field_name,kind in (('yellow_cards','yellow_card'),('red_cards','red_card')):
            total=r[field_name][side]; known=sum(e['side']==side and e['type']==kind for e in r['events'])
            collective[field_name]+=known if total is None else total; collective[field_name+'_complete_games']+=int(total is not None)
            coverage[('yellow' if kind=='yellow_card' else 'red')+'_events_complete_games']+=int(total is not None and total==known)
        for k,row in individual_game(r,side).items(): individual[k].append(row)
    collective.update(statistics.chronology_info(games))
    collective['biggest_wins']=extremes(summaries,True); collective['biggest_losses']=extremes(summaries,False)
    leaders=[]
    for k,rows in individual.items():
        pid=rows[-1]['player_id']; p=ctx.players.get(pid)
        leaders.append({'player_id':pid,'player_name':p['name'] if p else rows[-1]['player_name'],'unlinked':pid is None,'historical_names':sorted({r['player_name'] for r in rows}),**totals(rows)})
    leaders.sort(key=lambda p:(p['player_name'].casefold(),p['player_id'] or ''))
    relevant_parts=[{**p,'season':ctx.editions[p['edition_id']]['season'],'competition_id':ctx.editions[p['edition_id']]['competition_id'],'competition_name':ctx.comps[ctx.editions[p['edition_id']]['competition_id']]['name']} for p in parts if competition is None or competition=='id:'+ctx.editions[p['edition_id']]['competition_id']]
    completed={r['fixture_id'] for r in all_games if r['fixture_id']}; upcoming=[]
    for f in competitions.fixtures(db,team_id=tid,status='scheduled'):
        e=ctx.editions[f['edition_id']]; k='id:'+e['competition_id']
        if f['id'] not in completed and (competition is None or competition==k):
            m=history.fixture_match(db,f['id']); upcoming.append({**f,'season':e['season'],'competition_name':ctx.labels[k],'match_id':m['id'] if m else None,'match_status':m['status'] if m else None,'competition_id':e['competition_id']})
    upcoming.sort(key=lambda f:(f['season'], f['week'] is None,f['week'] or 0,f['date'] or '',f['id']))
    return {'team':team,'roster':editor.roster(db,tid),'competition_options':ctx.options(keys),'competition':competition,'collective':collective,'individuals':leaders,'coverage':coverage,'honours':[h for h,k in title_pairs if competition is None or k==competition],'participations':relevant_parts,'upcoming':upcoming,'results':summaries}


def extremes(matches,win):
    eligible=[r for r in matches if r['outcome']==('V' if win else 'D')]
    if not eligible: return []
    margin=max(abs(r['goals_for']-r['goals_against']) for r in eligible)
    return [r for r in eligible if abs(r['goals_for']-r['goals_against'])==margin]


def player_home(db,pid,team_id=None,competition=None,fallback=None):
    ctx=Context(db); p=ctx.players.get(pid); related=[]
    for r in ctx.results:
        for side in SIDES:
            row=individual_game(r,side).get(('id',pid))
            if row is not None: related.append((r,side,row))
    require(p is not None or related or fallback is not None,'Jogador inexistente no cadastro e no histórico.',404)
    # Include all career teams known from explicit result references and current club.
    teams={r[side+'_team_id'] for r,side,_ in related}
    if p and p['team_id']: teams.add(p['team_id'])
    for tr in db.execute('SELECT from_team,to_team FROM transfers WHERE player_id=?',(pid,)):
        teams.update(t for t in tr if t is not None)
    keys=[r['competition_key'] for r,side,_ in related]
    require(team_id is None or team_id in teams,'Filtro de clube indisponível para este jogador.')
    require(competition is None or competition in keys,'Filtro de competição indisponível para este jogador.')
    from collections import Counter
    conflicts={rid for rid,n in Counter(r['id'] for r,_,_ in related).items() if n>1}
    selected=[(r,s,row) for r,s,row in related if (team_id is None or team_id==r[s+'_team_id']) and ctx.matches(r,competition)]
    chosen=[(r,s,row) for r,s,row in selected if r['id'] not in conflicts]
    rows=[row for _,_,row in chosen]; by_club=defaultdict(list); by_comp=defaultdict(list)
    for r,s,row in chosen: by_club[r[s+'_team_id']].append(row); by_comp[r['competition_key']].append(row)
    profile=p or fallback or {'id':pid,'name':related[-1][2]['player_name'],'team_id':None}
    return {'player':profile,'archived':p is None,'historical_names':sorted({row['player_name'] for _,_,row in related}), 'team_options':[{'value':tid,'label':ctx.teams[tid]['name']} for tid in sorted(teams,key=lambda tid:ctx.teams[tid]['name'].casefold())], 'competition_options':ctx.options(keys),'team_id':team_id,'competition':competition,'conflicting_result_ids':sorted({r['id'] for r,_,_ in selected if r['id'] in conflicts}),'totals':totals(rows),'by_club':[{'team_id':tid,**totals(rs)} for tid,rs in by_club.items()],'by_competition':[{'competition_key':k,'competition_name':ctx.labels[k],**totals(rs)} for k,rs in by_comp.items()],'results':[{**ctx.result_summary(r,s),**row} for r,s,row in chosen]}


def coach_home(db,cid,team_id=None,competition=None):
    c=one(db,'coaches',cid); p=editor.coach_player(db,cid); pid=editor.coach_player_id(cid)
    return {'coach':c,'player':p,'career':player_home(db,pid,team_id,competition,fallback={'id':pid,'name':c['name'],'team_id':None})}
