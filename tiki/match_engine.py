"""Pure match state machine. No HTTP, database, transfers or club editing."""
from copy import deepcopy
from random import SystemRandom
from .store import require, RuleError

RNG=SystemRandom()
SIDES=('away','home')
def other(side): return 'away' if side=='home' else 'home'
def log(s,kind,minute=None,**data):
    base=s['minutes'][s['round']-1]
    if minute is None:
        minute=max(base,s['events'][-1]['minute'] if s['events'] and s['events'][-1]['round']==s['round'] else base)
    s['events'].append({'seq':len(s['events'])+1,'round':s['round'],'minute':minute, 'type':kind,**data})
def next_minute(s):
    base=s['minutes'][s['round']-1]
    return max(base, s['events'][-1]['minute'] if s['events'] and s['events'][-1]['round']==s['round'] else base) + (1 if s.get('timeline_version',1)>=2 else 0)
def condition(s,p): return s['players'][p]['condition']
def position_penalty(s,p,role):
    # OVR e atributos impressos não mudam. O redutor vale apenas na função exercida.
    natural_keeper=s['players'][p]['position']=='GOL'
    return 10 if natural_keeper != (role=='goalkeeper') else 0

def score(s,p,action,role='outfield'):
    c=condition(s,p); return s['players'][p][{'ATK':'atk','DEF':'defense','CTRL':'ctrl'}[action]]-2*c['energy']-5*c['injury']-position_penalty(s,p,role)
def energy(s,p,n=1):
    c=condition(s,p); c['energy']+=n
    if c['energy']>=8 and c['risk']==0: c['risk']=1

def risk(s,p,minute=None):
    c=condition(s,p)
    if c['risk']:
        d=RNG.randint(1,8); new=max(0,c['risk']-d+1); c['injury']+=new; old=c['risk']; c['risk']=min(8,old+1)
        log(s,'risk',minute,player=p,die=d,risk_before=old,injury_added=new)

def wear(s,p,minute=None): risk(s,p,minute); energy(s,p)
def collective(s,side):
    for p in s['sides'][side]['hand']:
        c=condition(s,p)
        if c['risk']: c['risk']=min(8,c['risk']+1)
        else: energy(s,p)
    log(s,'collective_wear',side=side,players=list(s['sides'][side]['hand']))
def side_zone(s,side): return s['sides'][side]
def ordered(s,phase): s['phase']=phase; s['turn']='away'
def next_side(s):
    if s['turn']=='away': s['turn']='home'; return False
    s['turn']=None; return True

def selection_phase(s): return 'choose_player' if s.get('flow_version',1)>=2 else 'choose'

def allowed_actions(s,side):
    """A posse, e nunca a posição original do atleta, determina a ação do duelo."""
    return ('ATK','CTRL') if s['possession']==side else ('DEF','CTRL')

def eligible_active(s,side):
    z=side_zone(s,side)
    return z['hand']+([z['goalkeeper']] if s.get('keeper_rules_version',1)>=2 and z['goalkeeper'] is not None else [])

def extra_schedule(minutes,enabled,extra_minutes=None):
    require(type(enabled) is bool,'Configuração de prorrogação inválida.')
    if not enabled:
        require(extra_minutes is None,'Minutos extras exigem prorrogação habilitada.')
        return None
    start=max(90,minutes[9]+5)
    if extra_minutes is None: extra_minutes=[start,start+8,start+15,start+23]
    require(isinstance(extra_minutes,list) and len(extra_minutes)==4 and all(type(x) is int for x in extra_minutes) and all(b-a>=5 for a,b in zip([minutes[9]]+extra_minutes,extra_minutes)), 'Informe quatro minutos-base da prorrogação, posteriores aos regulamentares, com intervalo mínimo de 5 minutos.')
    return list(extra_minutes)

def new_match(home,away,lineups,players,minutes,referee,second_half_possession,reserve_limit,sub_limit,first_possession='home',timeline_version=2,penalty_grid_cols=6,flow_version=2,duel_rules_version=2,keeper_rules_version=2,extra_time_enabled=False,extra_time_minutes=None,shootout_enabled=False):
    gap=5 if timeline_version>=2 else 4
    require(len(minutes)==10 and all(type(x) is int and x>=0 for x in minutes) and (minutes[0]==0 if timeline_version>=2 else minutes[0]>=1) and all(b-a>=gap for a,b in zip(minutes,minutes[1:])), f'Informe 10 minutos-base, iniciando em 0 na nova cronologia, com intervalo mínimo de {gap} minutos.')
    require(first_possession in (*SIDES,'random') and second_half_possession in (*SIDES,'opposite'),'Configuração de posse inválida.')
    extra_time_minutes=extra_schedule(minutes,extra_time_enabled,extra_time_minutes)
    for ls in lineups.values():
        require(len(ls['reserves'])<=reserve_limit,'Limite de reservas excedido.')
    # Resolve apenas no início efetivo, depois das validações. Nunca ao consultar/importar.
    kickoff_method='random' if first_possession=='random' else 'manual'
    if kickoff_method=='random': first_possession=RNG.choice(SIDES)
    if second_half_possession=='opposite': second_half_possession=other(first_possession)
    s={'keeper_rules_version':keeper_rules_version,'duel_rules_version':duel_rules_version,'flow_version':flow_version,'timeline_version':timeline_version,'penalty_grid_cols':penalty_grid_cols,'home':home,'away':away,'round':1,'minutes':minutes,'referee':referee,'second_half_possession':second_half_possession,'first_possession':first_possession,'possession':first_possession,'reserve_limit':reserve_limit,'sub_limit':sub_limit,'score':{'home':0,'away':0},'official_score':None,'status':'playing','players':deepcopy(players),'initial_players':deepcopy(players),'lineups':deepcopy(lineups),'sides':{},'events':[],'choices':{},'cards':{},'goal':False,'pending':None}
    if extra_time_enabled: s.update(extra_time_enabled=True,extra_time_minutes=extra_time_minutes,regulation_score=None,extra_time_first_possession=None)
    if shootout_enabled: s.update(shootout_enabled=True)
    for side,ls in lineups.items():
        deck=list(ls['outfield']); RNG.shuffle(deck)
        s['sides'][side]={'goalkeeper':ls['goalkeeper'],'hand':deck[:3],'deck':deck[3:],'discard':[],'reserves':list(ls['reserves']),'removed':[],'substitutions':0,'initial_deck':deck[:]}
    ordered(s,selection_phase(s))
    log(s,'kickoff',minute=0,possession=first_possession,**({'method':'random'} if kickoff_method=='random' else {}))
    return s

def finish(s,wo=None):
    s['status']='finished'; s['phase']='finished'; s['turn']=None; s['official_score']=dict(s['score'])
    if wo:
        w=other(wo); diff=s['score'][w]-s['score'][wo]
        if diff<3: s['official_score']={wo:0,w:3}
        log(s,'wo',side=wo,official_score=s['official_score'])
    log(s,'full_time',score=s['score'],official_score=s['official_score'],**({'shootout_score':s['shootout']['score'],'winner':s['shootout']['winner']} if s.get('shootout',{}).get('winner') else {}))

def goal(s,side,p,minute=None,penalty=False):
    s['score'][side]+=1; s['goal']=True; s['possession']=other(side); log(s,'goal',minute,side=side,player=p,penalty=penalty)

def after_lance(s):
    s['pending']=None; ordered(s,'renew')
    # A partir da rodada 8, inclusive tempos extras: coletivo obrigatório, sem descarte/compra.
    if s['round']>=8:
        for side in SIDES: collective(s,side)
        after_renew(s)

def after_renew(s):
    if s['goal'] and s['round']<len(s['minutes']) and s['round']!=12: ordered(s,'reorganize_goal')
    else: advance(s)

def advance(s):
    if s['round']==10 and s.get('extra_time_enabled'):
        s['regulation_score']=dict(s['score'])
        log(s,'regulation_end',score=dict(s['score']))
        if s['score']['home']==s['score']['away']:
            s['minutes']=s['minutes']+s['extra_time_minutes']
            s['round']=11; s['choices']={}; s['goal']=False; s['pending']=None
            s['extra_time_first_possession']=s['possession']=RNG.choice(SIDES)
            log(s,'extra_time_start',possession=s['possession'],method='random')
            ordered(s,'reorganize_half'); return
    if s['round']==len(s['minutes']):
        if s.get('shootout_enabled') and s['score']['home']==s['score']['away']: start_shootout(s)
        else: finish(s)
        return
    s['round']+=1; s['choices']={}; s['goal']=False; s['pending']=None
    if s['round']==6:
        s['possession']=s['second_half_possession']; log(s,'second_half',minute=s['minutes'][5] if s.get('timeline_version',1)>=2 else max(s['minutes'][4],s['events'][-1]['minute']),possession=s['possession']); ordered(s,'reorganize_half')
    elif s['round']==13:
        s['possession']=other(s['extra_time_first_possession']); log(s,'extra_time_second_half',possession=s['possession']); ordered(s,'reorganize_half')
    else: ordered(s,selection_phase(s))

def resolve_duel(s):
    a=s['possession']; d=other(a); ca=s['choices'][a]; cd=s['choices'][d]
    x=score(s,ca['player'],ca['action']); y=score(s,cd['player'],cd['action'])
    s['pending']={'attack':a,'defend':d,'results':{a:x,d:y},'original':{a:x,d:y}}
    new_rules=s.get('duel_rules_version',1)>=2
    loser=d if x>y or (new_rules and x==y) else a
    # Na regra nova, o defensor empatado pode tentar recuperar a posse por jogo brusco.
    log(s,'player_choices',minute=s['minutes'][s['round']-1],choices=deepcopy(s['choices']),results={a:x,d:y},position_penalties={side:position_penalty(s,s['choices'][side]['player'],'outfield') for side in SIDES})
    if x==y and not new_rules: normal_duel(s)
    else: s['phase']='rough'; s['turn']=loser

def normal_duel(s):
    p=s['pending']; a=p['attack']; d=p['defend']; ca=s['choices'][a]; cd=s['choices'][d]
    minute=next_minute(s)
    for side in SIDES:
        pid=s['choices'][side]['player']; wear(s,pid,minute)
    if s.get('duel_rules_version',1)>=2 and p['results'][a]==p['results'][d]:
        s['possession']=a
        log(s,'duel',minute,winner=None,tied=True,possession=a,results=p['results'],players={a:ca['player'],d:cd['player']},actions={a:ca['action'],d:cd['action']})
        # Empate não é vitória: não habilita finalização.
        after_lance(s); return
    winner=a if p['results'][a]>p['results'][d] else d
    s['possession']=winner
    log(s,'duel',minute,winner=winner,results=p['results'],players={a:ca['player'],d:cd['player']},actions={a:ca['action'],d:cd['action']})
    allowed=(winner==a and (ca['action']=='ATK' or cd['action']=='CTRL')) or (winner==d and cd['action']=='CTRL' and ca['action']=='ATK')
    if allowed: s['phase']='shoot'; s['turn']=winner
    else: after_lance(s)

def rough(s,side,use):
    if not use: normal_duel(s); return
    victim=other(side); pid=s['choices'][side]['player']; target=s['choices'][victim]['player']; p=s['pending']; ref=s['referee']
    die=RNG.randint(1,12); resist=RNG.randint(1,12); total=die+resist
    energy(s,pid); injury=0 if total>=9 else 1 if total>=7 else 2 if total>=5 else 3 if total>=3 else 4
    condition(s,target)['injury']+=injury
    log(s,'rough_play',next_minute(s),side=side,player=pid,target=target,die=die,resistance=resist,injury_added=injury)
    if die>ref['foul']:
        p['results'][side]+=die; normal_duel(s); return
    for st in SIDES: wear(s,s['choices'][st]['player'])
    minute=next_minute(s) if s.get('timeline_version',1)>=2 else s['minutes'][s['round']-1]; log(s,'penalty_awarded',minute,side=victim,offender=pid)
    s['possession']=victim; card=s['cards'].setdefault(pid,{'yellow':0,'red':False}); sent=False
    if die<=ref['red']:
        minute+=1; card['red']=True; sent=True; log(s,'red_card',minute,side=side,player=pid,direct=True)
    elif die<=ref['yellow']:
        minute+=1; card['yellow']+=1; log(s,'yellow_card',minute,side=side,player=pid)
        if card['yellow']==2:
            minute+=1; card['red']=True; sent=True; log(s,'red_card',minute,side=side,player=pid,direct=False)
    else:
        minute+=1; log(s,'warning',minute,side=side,player=pid)
    s['pending']={'penalty_side':victim,'penalty_minute':minute+1}
    if sent:
        z=side_zone(s,side); keeper_sent=pid==z['goalkeeper']
        if keeper_sent: z['goalkeeper']=None
        else: z['hand'].remove(pid)
        z['removed'].append(pid)
        if int(z['goalkeeper'] is not None)+len(z['hand'])+len(z['deck'])+len(z['discard'])<7: finish(s,wo=side); return
        if keeper_sent:
            s['phase']='replace_keeper'; s['turn']=side; return
        if z['discard']:
            s['phase']='replace_expulsion'; s['turn']=side; return
        z['hand'].append(z['deck'].pop(0))
    ordered(s,'reorganize_penalty')

def convert_grid(cell,rows,cols=8,target_cols=6):
    """Conversão provisória, simétrica, de 8 para 6 colunas; linhas antigas preservam regra anterior."""
    r,c=cell
    if rows==6: r={1:1,2:1,3:2,4:3,5:4,6:4}[r]
    if cols==8 and target_cols==6: c={1:1,2:2,3:2,4:3,5:4,6:5,7:5,8:6}[c]
    require(cols==target_cols or (cols,target_cols)==(8,6),'Mapas incompatíveis com o formato desta partida.')
    return r,c

def penalty_map_preview(player, field, target_cols):
    """Read-only view using the same coordinate conversion as the penalty engine.
    Repeated normalized shot cells preserve the weight of each original cell.
    """
    raw=player.get(field)
    rows=player.get('grid_rows',4); cols=player.get('grid_cols',8)
    result={'original_rows':rows,'original_cols':cols,'cells':None,'error':None}
    if raw is None or (field=='penalty_shot' and not raw):
        return result
    original=[tuple(raw)] if raw and isinstance(raw[0],int) else list(dict.fromkeys(tuple(c) for c in raw))
    try:
        result['cells']=[convert_grid(c,rows,cols,target_cols) for c in original]
        if field=='penalty_cover': result['cells']=sorted(set(result['cells']))
    except RuleError as exc:
        result['error']=str(exc)
    return result

def penalty_preview(s,side=None):
    """Expose the defending keeper and only the requesting attacker's eligible pool."""
    attacker=s['turn'] if s['phase']=='shootout' else s['pending']['penalty_side']; defender=other(attacker)
    cols=s.get('penalty_grid_cols',8); keeper=side_zone(s,defender)['goalkeeper']
    result={'attacker':attacker,'defender':defender,'keeper':keeper,'rows':4,'cols':cols,
            'coverage':penalty_map_preview(s['players'][keeper],'penalty_cover',cols),'shooters':{}}
    if side==attacker and s['turn']==side:
        z=side_zone(s,side)
        pool=shootout_available(s,side) if s['phase']=='shootout' else z['hand']+(z['discard'] if s['phase']=='reorganize_penalty' else [])
        result['shooters']={pid:penalty_map_preview(s['players'][pid],'penalty_shot',cols) for pid in pool}
        if s.get('keeper_rules_version',1)>=2 and (s['phase']!='shootout' or z['goalkeeper'] in pool):
            result['keeper_shooter']={'player':z['goalkeeper'],'map':penalty_map_preview(s['players'][z['goalkeeper']],'penalty_shot',cols)}
    return result

def penalty_outcome(s,side,pid):
    g=side_zone(s,other(side))['goalkeeper']; p=s['players'][pid]; keeper=s['players'][g]
    require(p['penalty_shot'], 'Carta do cobrador sem mapa de chute; escolha outra carta ou cancele a partida.')
    require(keeper['penalty_cover'] is not None,'Goleiro sem grid de defesa: pendência de regra, não será inventada uma cobertura.')
    raw=p['penalty_shot']
    # Compatibilidade com cartas e partidas persistidas antes da v0.2.
    targets=[tuple(raw)] if isinstance(raw[0],int) else list(dict.fromkeys(tuple(c) for c in raw))
    selected=targets[0] if len(targets)==1 else RNG.choice(targets)
    target_cols=s.get('penalty_grid_cols',8) # partidas já iniciadas preservam o formato anterior
    shot_cols=p.get('grid_cols',8); keeper_cols=keeper.get('grid_cols',8)
    cell=convert_grid(selected,p['grid_rows'],shot_cols,target_cols)
    coverage=sorted({convert_grid(c,keeper['grid_rows'],keeper_cols,target_cols) for c in keeper['penalty_cover']})
    covered=cell in coverage
    return dict(side=side,player=pid,keeper=g,cell=cell,saved=covered,shot_candidates=targets,selected_cell=selected,shot_grid_rows=p['grid_rows'],shot_grid_cols=shot_cols,keeper_grid_rows=keeper['grid_rows'],keeper_grid_cols=keeper_cols,normalized_grid_rows=4,normalized_grid_cols=target_cols,keeper_coverage=coverage)

def penalty(s,side,pid):
    require(pid in eligible_active(s,side),'Cobrador deve estar na mão ou ser o goleiro atual (regra nova).')
    outcome=penalty_outcome(s,side,pid); covered=outcome['saved']
    minute=s['pending']['penalty_minute']; log(s,'penalty',minute,**outcome)
    if not covered: goal(s,side,pid,minute,True)
    else: s['possession']=other(side)
    after_lance(s)

def field_players(s,side):
    """Atletas em campo, em ordem pública estável (nunca a ordem do deck)."""
    z=side_zone(s,side)
    return sorted([z['goalkeeper'],*z['hand'],*z['discard'],*z['deck']],key=lambda p:(s['players'][p]['name'].casefold(),p))

def shootout_minute(s):
    return max(120 if len(s['minutes'])==14 else 90,s['events'][-1]['minute'] if s['events'] else 0,s['minutes'][-1])

def start_shootout(s):
    first=RNG.choice(SIDES)
    eligible={side:field_players(s,side) for side in SIDES}
    s['shootout']={'first':first,'eligible':eligible,'excluded':{side:[] for side in SIDES},'kicks':[], 'score':{side:0 for side in SIDES},'winner':None}
    s['choices']={}; s['pending']=None; s['goal']=False
    log(s,'shootout_start',shootout_minute(s),first=first,score=dict(s['score']))
    if len(eligible['home'])!=len(eligible['away']):
        s['phase']='shootout_reduce'; s['turn']=max(SIDES,key=lambda side:len(eligible[side]))
    else: s['phase']='shootout'; s['turn']=first

def shootout_available(s,side):
    so=s['shootout']; pool=so['eligible'][side]
    previous=[k['player'] for k in so['kicks'] if k['side']==side]
    used=set(previous[(len(previous)//len(pool))*len(pool):])
    return [p for p in pool if p not in used]

def shootout_winner(kicks,scores):
    n={side:sum(k['side']==side for k in kicks) for side in SIDES}
    for side in SIDES:
        rival=other(side)
        if scores[side]>scores[rival]+max(0,5-n[rival]) and max(n.values())<=5: return side
    if n['home']==n['away'] and n['home']>=5 and scores['home']!=scores['away']:
        return max(SIDES,key=lambda side:scores[side])
    return None

def shootout_reduce(s,side,pid):
    so=s['shootout']; pool=so['eligible'][side]
    require(pid in pool and pid!=side_zone(s,side)['goalkeeper'],'Escolha um jogador de linha elegível para excluir da disputa.')
    pool.remove(pid); so['excluded'][side].append(pid)
    log(s,'shootout_exclusion',shootout_minute(s),side=side,player=pid)
    if len(pool)==len(so['eligible'][other(side)]): s['phase']='shootout'; s['turn']=so['first']

def shootout_kick(s,side,pid):
    require(pid in shootout_available(s,side),'Cobrador indisponível ou já utilizado neste ciclo.')
    so=s['shootout']; result=penalty_outcome(s,side,pid)
    if not result['saved']: so['score'][side]+=1
    kick={'number':len(so['kicks'])+1,**result,'score':dict(so['score'])}
    so['kicks'].append(kick); log(s,'shootout_kick',shootout_minute(s),**deepcopy(kick))
    winner=shootout_winner(so['kicks'],so['score'])
    if winner:
        so['winner']=winner; log(s,'shootout_end',shootout_minute(s),winner=winner,score=dict(so['score'])); finish(s)
    else: s['turn']=other(side)

def command(s,side,action,data):
    require(s['status']=='playing','Partida não está ativa.',409); require(side in SIDES,'Equipe inválida.')
    z=side_zone(s,side); phase=s['phase']
    if action=='substitute':
        require(phase==selection_phase(s) and not s['choices'],'Substituições somente entre rodadas, antes da escolha de cartas.')
        out=data.get('out'); incoming=data.get('in'); require(incoming in z['reserves'],'Reserva indisponível.'); require(z['substitutions']<s['sub_limit'],'Limite de substituições.')
        if out==z['goalkeeper']:
            z['goalkeeper']=incoming
        else:
            require(out in z['hand'],'Jogador de linha deve estar na mão.'); z['hand'][z['hand'].index(out)]=incoming
        z['reserves'].remove(incoming); z['removed'].append(out); z['substitutions']+=1; log(s,'substitution',side=side,out=out,incoming=incoming); return
    require(side==s['turn'],f'Vez de {s["turn"]}.',409)
    if phase=='choose_player' and action=='choose_player':
        pid=data.get('player'); require(pid in eligible_active(s,side),'Escolha uma carta da mão ou o goleiro atual (regra nova).')
        s['choices'][side]={'player':pid}
        log(s,'active_player',s['minutes'][s['round']-1],side=side,player=pid)
        if next_side(s): ordered(s,'choose_action')
    elif phase=='choose_action' and action=='choose_action':
        act=data.get('action'); require(act in allowed_actions(s,side),'Ação incompatível com posse.')
        s['choices'][side]['action']=act
        if next_side(s): resolve_duel(s)
    elif phase=='choose' and action=='choose':
        pid=data.get('player'); act=data.get('action'); require(pid in eligible_active(s,side),'Escolha uma carta da mão ou o goleiro atual (regra nova).'); require(act in allowed_actions(s,side),'Ação incompatível com posse.')
        s['choices'][side]={'player':pid,'action':act}
        if next_side(s): resolve_duel(s)
    elif phase=='rough' and action=='rough':
        require(type(data.get('use')) is bool,'use deve ser booleano.'); rough(s,side,data['use'])
    elif phase=='shoot' and action=='shoot':
        use=data.get('use'); require(type(use) is bool,'use deve ser booleano.')
        if use:
            p=s['choices'][side]['player']; g=side_zone(s,other(side))['goalkeeper']; a=s['pending']['original'][side]; d=score(s,g,'DEF',role='goalkeeper')
            minute=next_minute(s); wear(s,g,minute); log(s,'shot',minute,side=side,player=p,keeper=g,attack=a,defense=d,saved=a<=d,position_penalties={'shooter':position_penalty(s,p,'outfield'),'keeper':position_penalty(s,g,'goalkeeper')})
            if a>d: goal(s,side,p)
            else: s['possession']=other(side)
        else: log(s,'declined_shot',next_minute(s),side=side)
        after_lance(s)
    elif phase=='replace_keeper' and action=='replace_keeper':
        pid=data.get('player'); require(z['goalkeeper'] is None and pid in z['hand'],'Escolha um jogador da mão para assumir o gol.')
        z['hand'].remove(pid); z['goalkeeper']=pid
        log(s,'keeper_reassignment',side=side,player=pid)
        if z['discard']:
            s['phase']='replace_expulsion'; return
        z['hand'].append(z['deck'].pop(0)); ordered(s,'reorganize_penalty')
    elif phase=='replace_expulsion' and action=='replace_expulsion':
        pid=data.get('player'); require(pid in z['discard'],'Escolha uma carta descartada.'); z['discard'].remove(pid); z['hand'].append(pid); ordered(s,'reorganize_penalty')
    elif phase.startswith('reorganize_') and action=='reorganize':
        hand=data.get('hand'); pool=z['hand']+z['discard']; require(isinstance(hand,list) and all(isinstance(i,str) for i in hand) and len(hand)==3 and len(set(hand))==3 and set(hand)<=set(pool),'Escolha três cartas distintas da mão e descartes.')
        z['hand']=hand[:]; z['discard']=[i for i in pool if i not in hand]; log(s,'reorganize',side=side,reason=phase)
        if next_side(s):
            if phase=='reorganize_penalty': s['phase']='penalty'; s['turn']=s['pending']['penalty_side']
            elif phase=='reorganize_half': ordered(s,selection_phase(s))
            else: advance(s)
    elif phase=='penalty' and action=='penalty': penalty(s,side,data.get('player'))
    elif phase=='shootout' and action=='shootout_kick': shootout_kick(s,side,data.get('player'))
    elif phase=='shootout_reduce' and action=='shootout_reduce': shootout_reduce(s,side,data.get('player'))
    elif phase=='renew' and action=='draw' and s.get('flow_version',1)>=2:
        if z['deck']:
            z['hand'].append(z['deck'].pop(0)); s['phase']='discard'
        else:
            collective(s,side)
            if next_side(s): after_renew(s)
    elif phase=='discard' and action=='discard' and s.get('flow_version',1)>=2:
        pid=data.get('discard'); require(pid in z['hand'],'Escolha uma das quatro cartas, inclusive a recém-comprada.')
        z['hand'].remove(pid); z['discard'].append(pid); log(s,'renew',side=side)
        if next_side(s): after_renew(s)
        else: s['phase']='renew'
    elif phase=='renew' and action=='renew' and s.get('flow_version',1)==1:
        if z['deck']:
            pid=data.get('discard'); require(pid in z['hand'],'Escolha uma carta da mão para descartar.'); z['hand'].remove(pid); z['discard'].append(pid); z['hand'].append(z['deck'].pop(0)); log(s,'renew',side=side)
        else: collective(s,side)
        if next_side(s): after_renew(s)
    else: require(False,f'Ação {action} inválida na fase {phase}.',409)

def public_view(s,side=None):
    v=deepcopy(s); v.pop('initial_players',None); v.pop('lineups',None)
    # Todos os atributos públicos; deck e mão adversária não são revelados.
    for st,z in v['sides'].items():
        z.pop('initial_deck',None); z['deck_count']=len(z.pop('deck'))
        if st!=side: z['hand_count']=len(z.pop('hand'))
    v['substitutions_open'] = s['phase']==selection_phase(s) and not s['choices']
    if s['phase']=='choose': v['choices']={st:val for st,val in s['choices'].items() if st==side}
    if s['phase'] in ('choose_player','choose_action'):
        v['choices']={st:({**val} if st==side else {'player':val['player']}) for st,val in s['choices'].items()}
    if s['status']=='playing' and s['phase'] in ('choose','choose_player','choose_action'):
        v['allowed_actions']={st:list(allowed_actions(s,st)) for st in SIDES}
        v['active_action_scores']={st:{a:score(s,c['player'],a,'outfield') for a in allowed_actions(s,st)} for st,c in v['choices'].items()}
    for st,z in v['sides'].items():
        g=z['goalkeeper']; z['keeper_defense']=None if g is None else {'printed':s['players'][g]['defense'],'adjusted':score(s,g,'DEF',role='goalkeeper'),'position_penalty':position_penalty(s,g,'goalkeeper')}
    if s['status']=='playing' and s['phase'] in ('reorganize_penalty','penalty','shootout'):
        v['penalty_preview']=penalty_preview(s,side)
    if s['status']=='playing' and s['phase']=='shootout' and side==s['turn']:
        v['shootout_available']=shootout_available(s,side)
    return v
