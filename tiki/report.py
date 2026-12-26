"""Exportação de eventos, sem expor ordem do deck ou decisões pendentes."""
import json
from copy import deepcopy

LABELS = {
    'shootout_start':'Início da disputa de pênaltis','shootout_exclusion':'Ajuste de cobradores','shootout_kick':'Cobrança da disputa','shootout_end':'Fim da disputa de pênaltis',
    'kickoff':'Início da partida','second_half':'Início do segundo tempo',
    'regulation_end':'Fim do tempo regulamentar','extra_time_start':'Início da prorrogação','extra_time_second_half':'Segundo tempo da prorrogação',
    'active_player':'Jogador ativo revelado','player_choices':'Escolha dos jogadores','duel':'Duelo','rough_play':'Jogo brusco',
    'risk':'Teste de Risco','penalty_awarded':'Pênalti marcado','yellow_card':'Cartão amarelo',
    'red_card':'Cartão vermelho','warning':'Advertência verbal','penalty':'Cobrança de pênalti',
    'goal':'Gol','shot':'Finalização','declined_shot':'Finalização recusada',
    'collective_wear':'Desgaste coletivo','renew':'Renovação da mão','reorganize':'Reorganização da mão',
    'keeper_reassignment':'Recomposição do gol','substitution':'Substituição','wo':'WO','full_time':'Fim da partida',
}


def sporting_events(state):
    # A revelação registrada pela v0.2 era a seleção de cada rodada, não a
    # apresentação pré-jogo. Preservar os dados úteis, sem a etiqueta ambígua.
    events=[]
    for original in state.get('events',[]):
        e=deepcopy(original)
        if e['type'] in ('initial_reveal','pregame_reveal','lineup_reveal','deck_reveal','shuffle','initial_draw'):
            continue
        if e['type']=='duel_reveal': e['type']='player_choices'
        events.append(e)
    return events


def initial_lineups(state):
    """Escalação efetiva congelada no início; nunca consultar o elenco atual.

    Não revela a ordem do deck, mão, condições ou escolhas pendentes.
    Rascunhos e cancelamentos pré-jogo não têm escalação efetiva.
    """
    if 'lineups' not in state or 'initial_players' not in state:
        return None
    players = state['initial_players']
    def entry(pid):
        p = players[pid]
        return {'id': pid, 'name': p['name'], 'position': p['position']}
    return {
        side: {'goalkeeper': entry(ls['goalkeeper']),
               'outfield': [entry(pid) for pid in ls['outfield']],
               'reserves': [entry(pid) for pid in ls['reserves']]}
        for side in ('home', 'away') for ls in [state['lineups'][side]]
    }


def build(mid, state, version, names):
    players = {pid: {'name': p['name'], 'team_id':p.get('team_id')}
               for pid,p in state.get('players', {}).items()}
    return {
        'match_id':mid,'version':version,'status':state['status'],
        'complete':state['status']=='finished','competition':state.get('competition'),
        'teams': {side:{'id':state[side],'name':names[side]} for side in ('home','away')},
        'referee':state.get('referee'), 'base_minutes':state.get('minutes',[]),
        'score':state.get('score'),'official_score':state.get('official_score'),
        'cancel_reason':state.get('cancel_reason'), 'players':players,
        'duel_rules_version':state.get('duel_rules_version',1),'timeline_version':state.get('timeline_version',1),'flow_version':state.get('flow_version',1),
        'keeper_rules_version':state.get('keeper_rules_version',1),
        'penalty_grid':{'rows':4,'cols':state.get('penalty_grid_cols',8)},
        **({'extra_time_enabled':True,'extra_time_minutes':state['extra_time_minutes'],'regulation_score':state.get('regulation_score'),'extra_time_played':len(state['minutes'])==14} if state.get('extra_time_enabled') else {}),
        **({'shootout_enabled':True,'shootout':deepcopy(state.get('shootout'))} if state.get('shootout_enabled') else {}),
        'lineups':initial_lineups(state),
        'events':sporting_events(state),
    }


def as_text(report):
    teams=report['teams']; names={k:v['name'] for k,v in teams.items()}
    names.update({k:v['name'] for k,v in report['players'].items()})
    def replace(value):
        if isinstance(value,str): return names.get(value,value)
        if isinstance(value,dict): return {names.get(k,k):replace(v) for k,v in value.items()}
        if isinstance(value,(list,tuple)): return [replace(v) for v in value]
        return value
    def scoreline(score):
        return '—' if score is None else f"{score['home']} x {score['away']}"
    def details(e):
        # Dados completos preservados no JSON; no TXT, IDs são traduzidos em nomes.
        kind=e['type']; d={k:v for k,v in e.items() if k not in ('seq','round','minute','type')}
        if kind=='kickoff' and d.get('method')=='random': return f"Sorteio da posse inicial: {names[d['possession']]}"
        if kind=='regulation_end': return scoreline(d['score'])
        if kind=='extra_time_start': return f"Sorteio da posse da prorrogação: {names[d['possession']]}"
        if kind=='extra_time_second_half': return f"Posse: {names[d['possession']]}"
        if kind=='keeper_reassignment': return f"{names[d['side']]}: {names.get(d['player'],d['player'])} assume o gol após expulsão."
        if kind=='active_player': return f"{names[d['side']]}: {names.get(d['player'],d['player'])}"
        if kind=='player_choices':
            actions={'ATK':'Ataque','DEF':'Defesa','CTRL':'Controle'}
            return ' | '.join(f"{names[side]}: {names.get(choice['player'],choice['player'])} ({actions.get(choice['action'],choice['action'])}{' · −10 improvisação' if d.get('position_penalties',{}).get(side) else ''})" for side,choice in sorted(d['choices'].items(),key=lambda item:item[0]!='home'))
        if kind=='duel' and d.get('tied'):
            return f"Empate ({d['results']['home']} x {d['results']['away']}) — {names[d['possession']]} mantém a posse; sem finalização."
        if kind=='goal': return f"{names.get(d['player'],d['player'])} ({names[d['side']]})"+(' — pênalti' if d.get('penalty') else '')
        if kind=='shootout_start': return 'Primeira cobrança: '+names[d['first']]
        if kind=='shootout_end': return f"{scoreline(d['score'])} — Vencedor: {names[d['winner']]}"
        if kind=='shootout_exclusion': return f"{names[d['side']]}: {names[d['player']]} fora da disputa"
        if kind=='shootout_kick': return f"#{d['number']} {names[d['player']]} x {names[d['keeper']]} — {'DEFESA' if d['saved'] else 'GOL'}; célula {d['cell']}; disputa {scoreline(d['score'])}"
        if kind=='penalty':
            return (f"{names.get(d['player'],d['player'])} x {names.get(d['keeper'],d['keeper'])}: "
                    f"célula {d['cell']} — {'DEFESA' if d['saved'] else 'GOL'}; "
                    +json.dumps(replace(d),ensure_ascii=False))
        if kind in ('yellow_card','red_card','warning'):
            return f"{names.get(d['player'],d['player'])} ({names[d['side']]})"+(' — segundo amarelo' if kind=='red_card' and not d.get('direct') else '')
        return json.dumps(replace(d),ensure_ascii=False)
    ref=report.get('referee') or {}
    lines=['TIKI-TAKTIKS CARD GAME — SÚMULA DE EVENTOS',
           f"Partida: {report['match_id']} | Revisão: {report['version']}",
           f"{names['home']} x {names['away']}",
           f"Competição: {report['competition'] or 'Não informada'}",
           f"Árbitro: {ref.get('name','Não informado')}",
           f"Estado: {report['status']}"+(' (registro parcial)' if not report['complete'] else ''),
           f"Placar de mesa: {scoreline(report['score'])}",
           f"Placar oficial: {scoreline(report['official_score'])}"]
    if report.get('extra_time_enabled'):
        lines.append('Prorrogação: '+('disputada / em disputa' if report['extra_time_played'] else 'prevista se empate'))
        lines.append('Placar no tempo regulamentar: '+scoreline(report['regulation_score']))
    if report.get('shootout_enabled'):
        so=report.get('shootout')
        lines.append('Disputa de pênaltis: '+(scoreline(so['score']) if so else 'prevista se empate'))
        if so and so['winner']: lines.append('Vencedor nos pênaltis: '+names[so['winner']])
    if report['cancel_reason']: lines.append('Motivo de cancelamento: '+report['cancel_reason'])
    lines+=['','ESCALAÇÕES INICIAIS']
    if report.get('lineups') is None:
        lines.append('Escalação inicial efetiva indisponível (partida não iniciada ou registro sem snapshot).')
    else:
        for side in ('home','away'):
            ls=report['lineups'][side]
            def player_line(p): return f"{p['name']} ({p['position']})"
            lines.extend(['', f"{teams[side]['name']} — {'Mandante' if side=='home' else 'Visitante'}",
                          f"Titulares ({1+len(ls['outfield'])}):",
                          '  Goleiro: '+player_line(ls['goalkeeper']),
                          '  Linha:'])
            lines.extend('    - '+player_line(p) for p in ls['outfield'])
            lines.append(f"Reservas ({len(ls['reserves'])}):")
            lines.extend('  - '+player_line(p) for p in ls['reserves'])
            if not ls['reserves']: lines.append('  Nenhum reserva.')
    lines+=['','EVENTOS (ordem de registro)']
    for e in report['events']:
        lines.append(f"{e['minute']:02d}' | R{e['round']:02d} | #{e['seq']:03d} | {LABELS.get(e['type'],e['type'])} — {details(e)}")
    if not report['events']: lines.append('Nenhum evento registrado.')
    return '\n'.join(lines)+'\n'
