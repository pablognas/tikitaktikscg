"""Read-only standings from the common official results; no stored aggregates."""
from collections import defaultdict, Counter
from itertools import combinations
from . import competitions, history
from .store import all_data, one, load


def outcome(gf, ga):
    return 'V' if gf > ga else 'D' if gf < ga else 'E'


def points(edition, gf, ga):
    return edition[{'V':'points_win','E':'points_draw','D':'points_loss'}[outcome(gf, ga)]]


def mini_table(ids, results, edition):
    """Only balanced, nonempty pair coverage; one application per tied block."""
    wanted=set(ids)
    pair_counts=Counter()
    mini={tid:[0,0,0] for tid in ids}
    for r in results:
        h,a=r['home_team_id'],r['away_team_id']
        if h not in wanted or a not in wanted:
            continue
        pair_counts[frozenset((h,a))]+=1
        gh,ga=r['official_score']['home'],r['official_score']['away']
        for tid,gf,gc in ((h,gh,ga),(a,ga,gh)):
            mini[tid][0]+=points(edition,gf,gc)
            mini[tid][1]+=gf-gc
            mini[tid][2]+=gf
    counts=[pair_counts[frozenset(pair)] for pair in combinations(ids,2)]
    if not counts or min(counts)==0 or len(set(counts))!=1:
        return None
    return {tid:tuple(v) for tid,v in mini.items()}


def rank(rows, results, edition):
    """Partition tied blocks, never break a sporting tie by name/ID."""
    blocks=[rows] if rows else []
    skipped=[]
    for criterion in ['points', *edition['tie_breakers']]:
        next_blocks=[]
        for block in blocks:
            if len(block)<=1:
                next_blocks.append(block); continue
            ids=[r['team_id'] for r in block]
            if criterion=='head_to_head':
                mini=mini_table(ids,results,edition)
                if mini is None:
                    skipped.append({'criterion':criterion,'team_ids':ids,'reason':'unbalanced_or_missing_matches'})
                    next_blocks.append(block); continue
                key=lambda r:mini[r['team_id']]
            elif criterion in ('yellow_cards','red_cards'):
                if any(r[criterion+'_complete_games']!=r['played'] for r in block):
                    skipped.append({'criterion':criterion,'team_ids':ids,'reason':'incomplete_cards'})
                    next_blocks.append(block); continue
                key=lambda r:-r[criterion]
            else:
                key=lambda r:r[criterion]
            partitions=defaultdict(list)
            for r in block: partitions[key(r)].append(r)
            next_blocks.extend(partitions[k] for k in sorted(partitions,reverse=True))
        blocks=next_blocks
    ordered=[]
    for block in blocks:
        position=len(ordered)+1
        ordered.extend({**r,'position':position,'tied':len(block)>1} for r in sorted(block,key=lambda r:(r['team_name'].casefold(),r['team_id'])))
    return {'rows':ordered,'skipped_tiebreakers':skipped}


def chronology_info(games):
    # Unknown order cannot be claimed to be recent. The historical key remains
    # the deterministic convention for dated games, with uncertainty exposed.
    dated=[(r,v) for r,v in games if any(r.get(k) is not None for k in ('sport_order','week','date'))]
    ordered=sorted(dated,key=lambda pair:history.chronology(pair[0]))
    modes={('order' if r['sport_order'] is not None else 'week' if r['week'] is not None else 'date') for r,_ in dated}
    keys=[history.chronology(r)[:-1] for r,_ in dated]
    # A shared week with a missing date is also ambiguous relative to dated games in that week.
    week_groups=defaultdict(list)
    for r,_ in dated:
        if r['sport_order'] is None and r['week'] is not None:
            week_groups[(r['season'],r['week'])].append(r['date'])
    ambiguous_weeks=any(len(dates)>1 and None in dates for dates in week_groups.values())
    missing=len(games)-len(dated)
    return {'last_five':[v for _,v in ordered[-5:]],'last_five_result_ids':[r['id'] for r,_ in ordered[-5:]],
            'chronology_unknown_games':missing,'chronology_incomplete':bool(missing or len(modes)>1 or len(keys)!=len(set(keys)) or ambiguous_weeks)}


def standings(db, eid):
    edition=one(db,'editions',eid)
    edition['tie_breakers']=edition.get('tie_breakers',competitions.DEFAULT_TIE_BREAKERS)
    teams={t['id']:t['name'] for t in all_data(db,'teams')}
    participants=competitions.participants(db,eid)
    rows={p['team_id']:{'team_id':p['team_id'],'team_name':teams[p['team_id']], 'participation_id':p['id'],'group_id':p['group_id'],
          **dict.fromkeys(('points','played','wins','draws','losses','goals_for','goals_against','goal_difference','yellow_cards','red_cards','yellow_cards_complete_games','red_cards_complete_games'),0)} for p in participants}
    games=defaultdict(list)
    results=history.results(db,edition_id=eid)
    fixtures={f['id']:f for f in competitions.fixtures(db,eid)}
    for result in results:
        r=result.copy()
        # Agenda only supplies missing chronology; never a second source of scores.
        f=fixtures.get(r['fixture_id'])
        if f and all(r[k] is None for k in ('sport_order','week','date')):
            r.update(week=f['week'],date=f['date'])
        for side,other in (('home','away'),('away','home')):
            tid=r[side+'_team_id']; row=rows[tid]
            gf,gc=r['official_score'][side],r['official_score'][other]; v=outcome(gf,gc)
            row['played']+=1; row[{'V':'wins','E':'draws','D':'losses'}[v]]+=1
            row['points']+=points(edition,gf,gc)
            row['goals_for']+=gf; row['goals_against']+=gc; row['goal_difference']+=gf-gc
            for field,event in (('yellow_cards','yellow_card'),('red_cards','red_card')):
                total=r[field][side]
                if total is None:
                    row[field]+=sum(e['side']==side and e['type']==event for e in r['events'])
                else:
                    row[field]+=total; row[field+'_complete_games']+=1
            games[tid].append((r,v))
    for tid,row in rows.items(): row.update(chronology_info(games[tid]))
    general=rank(list(rows.values()),results,edition)
    groups=[{**g,**rank([r for r in rows.values() if r['group_id']==g['id']],results,edition)} for g in competitions.groups(db,eid)]
    ungrouped=rank([r for r in rows.values() if r['group_id'] is None],results,edition)
    return {'edition_id':eid,'tie_breakers':['points',*edition['tie_breakers']], 'result_count':len(results),'general':general,'groups':groups,'ungrouped':ungrouped}
