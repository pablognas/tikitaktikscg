"""Exportação de eventos, sem expor ordem do deck ou decisões pendentes."""
import json
from copy import deepcopy

LABELS = {
    'kickoff':'Início da partida','second_half':'Início do segundo tempo',
    'active_player':'Jogador ativo revelado','player_choices':'Escolha dos jogadores','duel':'Duelo','rough_play':'Jogo brusco',
    'risk':'Teste de Risco','penalty_awarded':'Pênalti marcado','yellow_card':'Cartão amarelo',
    'red_card':'Cartão vermelho','warning':'Advertência verbal','penalty':'Cobrança de pênalti',
    'goal':'Gol','shot':'Finalização','declined_shot':'Finalização recusada',
    'collective_wear':'Desgaste coletivo','renew':'Renovação da mão','reorganize':'Reorganização da mão',
    'substitution':'Substituição','wo':'WO','full_time':'Fim da partida',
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
        'penalty_grid':{'rows':4,'cols':state.get('penalty_grid_cols',8)},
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
        if kind=='active_player': return f"{names[d['side']]}: {names.get(d['player'],d['player'])}"
        if kind=='player_choices':
            actions={'ATK':'Ataque','DEF':'Defesa','CTRL':'Controle'}
            return ' | '.join(f"{names[side]}: {names.get(choice['player'],choice['player'])} ({actions.get(choice['action'],choice['action'])}{' · −10 improvisação' if d.get('position_penalties',{}).get(side) else ''})" for side,choice in sorted(d['choices'].items(),key=lambda item:item[0]!='home'))
        if kind=='duel' and d.get('tied'):
            return f"Empate ({d['results']['home']} x {d['results']['away']}) — {names[d['possession']]} mantém a posse; sem finalização."
        if kind=='goal': return f"{names.get(d['player'],d['player'])} ({names[d['side']]})"+(' — pênalti' if d.get('penalty') else '')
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
    if report['cancel_reason']: lines.append('Motivo de cancelamento: '+report['cancel_reason'])
    lines+=['','EVENTOS (ordem de registro)']
    for e in report['events']:
        lines.append(f"{e['minute']:02d}' | R{e['round']:02d} | #{e['seq']:03d} | {LABELS.get(e['type'],e['type'])} — {details(e)}")
    if not report['events']: lines.append('Nenhum evento registrado.')
    return '\n'.join(lines)+'\n'
