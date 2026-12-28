"""Read-only shared head-to-head view, derived exclusively from official results."""
from . import profiles, statistics
from .store import require


def season_key(r):
    season = r['season'] or (r['date'][:4] if r['date'] else None)
    return 'season:'+season if season else 'none'


def streaks(outcomes):
    current=longest=0
    for outcome in outcomes:
        current=0 if outcome=='D' else current+1
        longest=max(longest,current)
    return {'current_unbeaten':current,'longest_unbeaten':longest}


def comparison(db, first, second, competition=None, season=None, home_team_id=None):
    require(first!=second,'Escolha dois clubes distintos.')
    ctx=profiles.Context(db)
    ids=sorted((first,second))
    require(all(t in ctx.teams for t in ids),'Clube inexistente.',404)
    a,b=ids
    games=[r for r in ctx.results if {r['home_team_id'],r['away_team_id']}==set(ids)]
    keys={r['competition_key'] for r in games}
    seasons={season_key(r) for r in games}
    require(competition is None or competition in keys,'Filtro de competição indisponível para este retrospecto.')
    require(season is None or season in seasons,'Filtro de temporada indisponível para este retrospecto.')
    require(home_team_id is None or home_team_id in ids,'Mando deve pertencer a um dos clubes.')
    selected=[r for r in games if ctx.matches(r,competition) and (season is None or season_key(r)==season) and (home_team_id is None or r['home_team_id']==home_team_id)]
    result_rows=[]
    for r in selected:
        result_rows.append({**ctx.result_summary(r,'home'),'official_score':r['official_score'],'field_score':r['field_score'], 'chronology_known':any(r[k] is not None for k in ('sport_order','week','date'))})
    rows=[]
    for tid in ids:
        summaries=[]; chronology=[]
        totals=dict.fromkeys(('played','wins','draws','losses','goals_for','goals_against','yellow_cards','red_cards','yellow_cards_complete_games','red_cards_complete_games','shootout_wins'),0)
        for r in selected:
            side='home' if r['home_team_id']==tid else 'away'; other='away' if side=='home' else 'home'
            m=ctx.result_summary(r,side); summaries.append(m); chronology.append((r,m['outcome']))
            totals['played']+=1; totals[{'V':'wins','E':'draws','D':'losses'}[m['outcome']]]+=1
            totals['goals_for']+=m['goals_for']; totals['goals_against']+=m['goals_against']
            for k,kind in (('yellow_cards','yellow_card'),('red_cards','red_card')):
                n=r[k][side]; totals[k]+=n if n is not None else sum(e['type']==kind and e['side']==side for e in r['events']); totals[k+'_complete_games']+=int(n is not None)
            if r['shootout_score'] is not None: totals['shootout_wins']+=int(r['shootout_score'][side]>r['shootout_score'][other])
        timing=statistics.chronology_info(chronology)
        # An undated season can only be safely compared within a known season; do not infer a streak from presentation order.
        reliable=bool(selected) and not timing['chronology_incomplete'] and all(season_key(r)!='none' for r in selected)
        n=totals['played']; totals['goal_difference']=totals['goals_for']-totals['goals_against']
        rows.append({'team_id':tid,'team_name':ctx.teams[tid]['name'],**totals,**timing,
                     'win_rate':round(100*totals['wins']/n,2) if n else None,
                     'reference_points_rate':round(100*(3*totals['wins']+totals['draws'])/(3*n),2) if n else None,
                     'biggest_wins':profiles.extremes(summaries,True),
                     **(streaks([v for _,v in chronology]) if reliable else {'current_unbeaten':None,'longest_unbeaten':None})})
    return {'pair':ids,'teams':rows,'competition_options':ctx.options(keys),
            'season_options':[{'value':s,'label':s[7:] if s.startswith('season:') else 'Temporada desconhecida'} for s in sorted(seasons,key=lambda s:(s=='none',s))],
            'filters':{'competition':competition,'season':season,'home_team_id':home_team_id},'results':result_rows}
