"""Restore administrative exports without executing SQL from uploaded databases."""
import json, sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4
from . import competitions, history, honours, editor, data_export, match_engine as game
from .store import transaction, load, dump, require, RuleError, all_data, migrate_contract

LEGACY_TABLES=('teams','players','referees','transfers','matches')
V2_TABLES=(*LEGACY_TABLES,'competitions','editions','participations')
V3_TABLES=(*V2_TABLES,'competition_groups','group_moves')
V4_TABLES=(*V3_TABLES,'fixtures')
V8_TABLES=(*V4_TABLES,'results')
V10_TABLES=(*V8_TABLES,'honours')
TABLES=(*V10_TABLES,'coaches')
MAX_BYTES=100*1024*1024
SIDES={'home','away'}
PHASES={'choose','choose_player','choose_action','discard','rough','shoot','renew','reorganize_goal','reorganize_half','reorganize_penalty','penalty','replace_expulsion','replace_keeper','shootout','shootout_reduce','finished','cancelled'}
COLS={'teams':('id','data'),'players':('id','team_id','data'),'referees':('id','data'),'transfers':('id','player_id','from_team','to_team','data','created_at'),'matches':('id','home','away','status','version','data'),'competitions':('id','data'),'editions':('id','competition_id','season','data'),'participations':('id','edition_id','team_id','data'),'competition_groups':('id','edition_id','name','visual_order','data'),'group_moves':('id','participation_id','from_group_id','to_group_id','sequence','data'),'fixtures':('id','edition_id','home_team_id','away_team_id','status','data'),'results':('id','fixture_id','edition_id','home_team_id','away_team_id','data'),'honours':('id','team_id','competition_id','edition_id','data'),'coaches':('id','team_id','data')}

def obj(x):
    require(isinstance(x,dict),'Esperado um objeto JSON.'); return x

def ident(x):
    require(isinstance(x,str) and bool(x.strip()),'Identificador inválido.'); return x

def integer(x,minimum=0):
    require(type(x) is int and x>=minimum,'Número inteiro inválido.'); return x

def player(p):
    p=migrate_contract(obj(p).copy()); pid=ident(p.pop('id')); p.setdefault('grid_cols',8)
    result={'id':pid,**editor.Player.model_validate(p).model_dump(mode='json')}
    editor.validate_coach_player_card(result)
    return result

def read_sqlite(raw):
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'upload.sqlite3'; p.write_bytes(raw)
        with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as db:
            db.row_factory=sqlite3.Row
            db.execute('PRAGMA trusted_schema=OFF'); db.execute('PRAGMA query_only=ON')
            tables={r[0]:r[1] for r in db.execute("SELECT name,type FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' AND type IN ('table','view')")}
            require(tables in tuple({t:'table' for t in schema} for schema in (TABLES,V10_TABLES,V8_TABLES,V4_TABLES,V3_TABLES,V2_TABLES,LEGACY_TABLES)),'Banco SQLite não corresponde ao esquema Tiki-Taktiks Card Game.')
            require(db.execute('PRAGMA quick_check').fetchone()[0]=='ok','Backup SQLite corrompido.')
            data={}
            for t in TABLES:
                if t not in tables: continue
                require(set(r[1] for r in db.execute(f'PRAGMA table_info({t})'))==set(COLS[t]),f'Esquema incompatível: {t}.')
                data[t]=[]
                for row in db.execute(f'SELECT * FROM {t} ORDER BY '+('rowid' if t=='matches' else 'id')):
                    d=obj(load(row['data'])).copy()
                    if t=='transfers':
                        require((d.get('player_id'),d.get('from_team_id'),d.get('to_team_id'))==(row['player_id'],row['from_team'],row['to_team']),'Transferência inconsistente no backup.')
                        d.update(id=row['id'],created_at=row['created_at'])
                    elif t=='matches':
                        require((d.get('home'),d.get('away'),d.get('status'))==(row['home'],row['away'],row['status']),'Partida inconsistente no backup.')
                        d.update(id=row['id'],version=row['version'])
                    else:
                        require(d.get('id')==row['id'],'ID inconsistente no backup.')
                        if t in ('players','coaches'): require(d.get('team_id')==row['team_id'],'Vínculo inconsistente no backup.')
                        if t in ('editions','participations','competition_groups','group_moves','fixtures','results','honours'):
                            require(all(d.get(k)==row[k] for k in COLS[t] if k not in ('id','data')), 'Vínculo de competição inconsistente no backup.')
                    data[t].append(d)
            return 'all',data

def parse(raw):
    require(0<len(raw)<=MAX_BYTES,'Arquivo vazio ou maior que 100 MiB.',413 if len(raw)>MAX_BYTES else 422)
    if raw.startswith(b'SQLite format 3\x00'): return read_sqlite(raw)
    root=obj(json.loads(raw.decode('utf-8-sig')))
    require(type(root.get('schema_version')) is int and root['schema_version'] in (1,2,3,4,5,6,7,8,9,10,11,12) and root.get('administrative') is True,'Use um JSON administrativo exportado em Dados (não uma súmula).')
    allowed={1:LEGACY_TABLES,2:V2_TABLES,3:V3_TABLES,4:V4_TABLES,5:V8_TABLES,6:V8_TABLES,7:V8_TABLES,8:V8_TABLES,9:V10_TABLES,10:V10_TABLES,11:TABLES,12:TABLES}[root['schema_version']]
    scope=root.get('scope'); require(scope in ('all',*allowed),'Escopo inválido.')
    data=obj(root.get('data')); require(set(data)==(set(allowed) if scope=='all' else {scope}),'Categorias ausentes ou inesperadas no arquivo.')
    return scope,data

def match_state(m):
    if m.get('fixture_id') is not None: ident(m['fixture_id'])
    home=ident(m['home']); away=ident(m['away']); require(home!=away,'Partida com equipes iguais.')
    status=m['status']; require(status in ('draft','playing','finished','cancelled'),'Status de partida inválido.')
    minutes=m['minutes']; require(isinstance(minutes,list) and len(minutes) in (10,14) and all(type(x) is int and x>=0 for x in minutes) and all(b>a for a,b in zip(minutes,minutes[1:])),'Minutos-base inválidos.')
    # Rascunhos podem guardar a configuração ainda não resolvida; partidas iniciadas, só resultados.
    started='sides' in m
    require(type(m.get('shootout_enabled',False)) is bool,'Configuração de disputa inválida.')
    require('shootout' not in m or started and m.get('shootout_enabled'),'Disputa sem configuração.')
    enabled=m.get('extra_time_enabled',False)
    extra=game.extra_schedule(minutes[:10],enabled,m.get('extra_time_minutes'))
    if enabled: require(m.get('extra_time_minutes')==extra,'Calendário da prorrogação ausente.')
    if len(minutes)==14:
        require(started and enabled and minutes[10:]==extra and m.get('extra_time_first_possession') in SIDES,'Prorrogação inconsistente.')
        reg=obj(m.get('regulation_score')); require(set(reg)==SIDES,'Placar regulamentar inválido.'); [integer(v) for v in reg.values()]
        require(reg['home']==reg['away'] and integer(m['round'],1)>=11,'Prorrogação exige empate regulamentar.')
    else:
        require(m.get('extra_time_first_possession') is None,'Posse extra antes da prorrogação.')
        reg=m.get('regulation_score')
        if reg is not None:
            require(enabled and started and status=='finished' and set(obj(reg))==SIDES,'Placar regulamentar inconsistente.'); [integer(v) for v in reg.values()]
    require(m['first_possession'] in (SIDES if started else SIDES | {'random'}) and m['second_half_possession'] in (SIDES if started else SIDES | {'opposite'}),'Posse inicial inválida.')
    for k in ('reserve_limit','sub_limit'): require(integer(m[k])<=5,'Limite inválido.')
    ref=obj(m['referee']); editor.Referee.model_validate({k:v for k,v in ref.items() if k!='id'})
    ident(m['referee_id'])
    duel_version=m.get('duel_rules_version',1); require(type(duel_version) is int and duel_version in (1,2),'Versão da regra de duelo inválida.')
    keeper_version=m.get('keeper_rules_version',1); require(type(keeper_version) is int and keeper_version in (1,2),'Versão da regra de goleiro inválida.')
    if 'sides' not in m:
        require(status in ('draft','cancelled'),'Estado de partida incompleto.')
        prep=obj(m['preparation']); require(set(prep)==SIDES,'Preparação incompleta.')
        for side in SIDES:
            q=obj(prep[side]); ls=q['lineup'];
            if ls is not None: editor.Lineup.model_validate(ls)
            for c in obj(q['conditions']).values(): editor.Condition.model_validate(c)
        return
    require(status!='draft' and m['phase'] in PHASES and integer(m['round'],1)<=len(minutes),'Fase ou rodada inválida.')
    require(m['possession'] in SIDES and (m['turn'] in SIDES if status=='playing' else m['turn'] is None),'Controle de partida inválido.')
    require((status=='playing' and m['phase'] not in ('finished','cancelled')) or (status!='playing' and m['phase']==status),'Fase incompatível com status.')
    for k in ('score','official_score'):
        if k=='official_score' and m[k] is None: continue
        require(set(obj(m[k]))==SIDES,'Placar inválido.'); [integer(v) for v in m[k].values()]
    ps=obj(m['players']); initial=obj(m['initial_players']); require(set(ps)==set(initial),'Atletas iniciais inconsistentes.')
    for pid,p in ps.items():
        require(pid==player(p)['id']==player(initial[pid])['id'] and p['condition'] is not None and initial[pid]['condition'] is not None,'Atleta de partida inválido.')
    zones=obj(m['sides']); require(set(zones)==SIDES and set(obj(m['lineups']))==SIDES,'Zonas de jogo incompletas.')
    used=[]
    for side,z in zones.items():
        ls=editor.Lineup.model_validate(m['lineups'][side]); ids=[ls.goalkeeper,*ls.outfield,*ls.reserves]
        if z['goalkeeper'] is None:
            require(keeper_version==2 and (status!='playing' or (m['phase']=='replace_keeper' and m['turn']==side)),'Goleiro ausente fora da reposição.')
            current=[]
        else: current=[ident(z['goalkeeper'])]
        for k in ('hand','deck','discard','reserves','removed','initial_deck'):
            require(isinstance(z[k],list),f'Zona inválida: {k}.'); [ident(i) for i in z[k]]
            if k!='initial_deck': current.extend(z[k])
        require(len(current)==len(set(current)) and set(current)==set(ids) and set(z['initial_deck'])==set(ls.outfield) and len(z['initial_deck'])==len(ls.outfield),'Cartas ausentes ou repetidas no estado de jogo.')
        require(integer(z['substitutions'])<=m['sub_limit'],'Substituições inválidas.'); used.extend(current)
    require(len(used)==len(set(used)) and set(used)==set(ps),'Elencos da partida inconsistentes.')
    flow=m.get('flow_version',1); require(type(flow) is int and flow in (1,2),'Versão do fluxo inválida.')
    choices=obj(m['choices'])
    for side,c in choices.items():
        require(side in SIDES and c['player'] in ps and (c.get('action') in ('ATK','DEF','CTRL') or (flow==2 and m['phase'] in ('choose_player','choose_action','cancelled') and 'action' not in c)),'Escolha de carta inválida.')
    if status=='playing' and flow==2:
        if m['phase']=='choose_player':
            require(set(choices)==(set() if m['turn']=='away' else {'away'}) and all('action' not in c for c in choices.values()),'Seleção de atleta inconsistente.')
        if m['phase']=='choose_action':
            require(set(choices)==SIDES and {k for k,c in choices.items() if 'action' in c}==(set() if m['turn']=='away' else {'away'}),'Seleção de ação inconsistente.')
        if m['phase'] in ('choose_player','choose_action'):
            require(all((c['player'] in zones[k]['hand'] or (keeper_version==2 and c['player']==zones[k]['goalkeeper'])) for k,c in choices.items()),'Atleta ativo fora da mão.')
        if m['phase']=='discard':
            require(len(zones[m['turn']]['hand'])==4,'Descarte pendente exige quatro cartas.')
    if m['phase']=='replace_keeper':
        require(keeper_version==2 and zones[m['turn']]['goalkeeper'] is None and len(zones[m['turn']]['hand'])==3 and isinstance(m['pending'],dict) and m['pending'].get('penalty_side') in SIDES,'Reposição de goleiro inconsistente.')
    for pid,c in obj(m['cards']).items():
        require(pid in ps and type(c['red']) is bool,'Cartão inválido.'); integer(c['yellow'])
    require(type(m['goal']) is bool and (m['pending'] is None or isinstance(m['pending'],dict)),'Lance pendente inválido.')
    so=m.get('shootout')
    require(m['phase'] not in ('shootout','shootout_reduce') or so is not None,'Disputa ausente.')
    if so is not None:
        so=obj(so); require(m.get('shootout_enabled') and m['round']==len(minutes) and m['score']['home']==m['score']['away'] and status in ('playing','finished','cancelled'),'Disputa fora de contexto.')
        require(so['first'] in SIDES and set(obj(so['eligible']))==SIDES and set(obj(so['excluded']))==SIDES,'Participantes inválidos.')
        for side in SIDES:
            pool=so['eligible'][side]; excluded=so['excluded'][side]
            require(isinstance(pool,list) and isinstance(excluded,list) and len(pool)>=7 and len(set(pool+excluded))==len(pool+excluded) and set(pool+excluded)==set(game.field_players(m,side)) and zones[side]['goalkeeper'] in pool,'Cobradores inválidos.')
        unequal=len(so['eligible']['home'])!=len(so['eligible']['away'])
        require(isinstance(so['kicks'],list) and (not unequal or not so['kicks']),'Quantidade de cobradores desigual.')
        scores={side:0 for side in SIDES}; histories={side:[] for side in SIDES}; winner=None
        for i,k in enumerate(so['kicks'],1):
            side=so['first'] if i%2 else game.other(so['first']); pool=so['eligible'][side]; h=histories[side]
            require(winner is None and k['number']==i and k['side']==side and k['player'] in pool and k['player'] not in h[len(h)//len(pool)*len(pool):] and k['keeper']==zones[game.other(side)]['goalkeeper'] and type(k['saved']) is bool,'Sequência de cobranças inválida.')
            h.append(k['player']); scores[side]+=not k['saved']; require(k['score']==scores,'Placar de cobrança inválido.')
            winner=game.shootout_winner(so['kicks'][:i],scores)
        require(so['score']==scores and so['winner']==winner,'Resultado da disputa inválido.')
        if status=='playing':
            expected=max(SIDES,key=lambda side:len(so['eligible'][side])) if unequal else (so['first'] if len(so['kicks'])%2==0 else game.other(so['first']))
            require(winner is None and m['phase']==('shootout_reduce' if unequal else 'shootout') and m['turn']==expected and m['official_score'] is None,'Controle da disputa inválido.')
        if status=='finished': require(winner is not None and m['official_score']==m['score'],'Disputa finalizada sem vencedor.')
    require(isinstance(m['events'],list),'Eventos inválidos.')
    for i,e in enumerate(m['events'],1):
        require(obj(e)['seq']==i and 1<=integer(e['round'],1)<=len(minutes) and isinstance(e['type'],str),'Sequência de eventos inválida.'); integer(e['minute'])

def normalize(table,record):
    d=obj(record).copy(); key=d.pop('id')
    if table=='transfers':
        integer(key,1); stamp=d.pop('created_at'); require(isinstance(stamp,str) and bool(stamp),'Data de transferência inválida.')
        migrate_contract(d)
        editor.Transfer.model_validate({k:d[k] for k in ('to_team_id','reason','reference','contract_until') if k in d})
        ident(d['player_id']); require(d['from_team_id']!=d['to_team_id'],'Transferência com origem e destino iguais.')
        require(type(d['default_lineup_invalidated']) is bool,'Histórico de transferência inválido.')
        if 'player_deleted' in d:
            require(type(d['player_deleted']) is bool,'Marcador de exclusão inválido.')
        if d.get('player_deleted'):
            require(isinstance(d.get('player_name'),str) and bool(d['player_name'].strip()),'Nome histórico do jogador excluído ausente.')
        return (key,d['player_id'],d['from_team_id'],d['to_team_id'],dump(d),stamp)
    ident(key)
    if table=='matches':
        version=integer(d.pop('version')); match_state(d)
        return (key,d['home'],d['away'],d['status'],version,dump(d))
    if table=='players':
        p=player({'id':key,**d}); return (key,p['team_id'],dump(p))
    if table in ('competitions','editions','participations','competition_groups','group_moves','fixtures','results','honours'):
        model={'competitions':competitions.Competition,'editions':competitions.Edition,'participations':competitions.Participation,'competition_groups':competitions.Group,'group_moves':competitions.GroupMove,'fixtures':competitions.Fixture,'results':history.Result,'honours':honours.Honour}[table]
        d={'id':key,**model.model_validate(d).model_dump(mode='json')}
        return tuple(d[k] if k!='data' else dump(d) for k in COLS[table])
    if table=='coaches':
        d={'id':key,**editor.Coach.model_validate(d).model_dump(mode='json')}
        return (key,d['team_id'],dump(d))
    model=editor.Team if table=='teams' else editor.Referee
    d={'id':key,**model.model_validate(d).model_dump(mode='json')}; return (key,dump(d))

def check_references(db):
    require(not db.execute('PRAGMA foreign_key_check').fetchone(),'Referências ausentes entre os registros importados.')
    editor.check_coach_players(db)
    competitions.check_group_history(db)
    honours.validate_all(db)
    for result in all_data(db,'results'): history.check_result(db,result)
    for t in all_data(db,'teams'):
        if t['default_lineup'] is not None: editor.validate_lineup(db,t['id'],t['default_lineup'])
    active=set(); players={p['id']:p for p in all_data(db,'players')}; refs={r['id'] for r in all_data(db,'referees')}
    for r in db.execute('SELECT player_id,data FROM transfers'):
        d=load(r['data'])
        require(r['player_id'] in players or (d.get('player_deleted') is True and isinstance(d.get('player_name'),str) and bool(d['player_name'].strip())), 'Jogador da transferência não cadastrado.')
    for m in all_data(db,'matches'):
        require(m['referee_id'] in refs,'Árbitro da partida não cadastrado.')
        if m['status']=='playing':
            require(set(m.get('players',{}))<=set(players),'Jogador da partida ativa não cadastrado.')
            for side in SIDES:
                tid=m[side]; require(tid not in active,'Equipe em mais de uma partida ativa.'); active.add(tid)
                ls=m['lineups'][side]; require(all(players[p]['team_id']==tid for p in [ls['goalkeeper'],*ls['outfield'],*ls['reserves']]),'Vínculo de jogador em partida ativa inconsistente.')

def restore(path,raw,mode,preview,confirm):
    try:
        scope,data=parse(raw)
        if scope=='all': data={t:data.get(t,[]) for t in TABLES}
        require(mode!='replace' or scope=='all','Somente exportações completas podem substituir a campanha.')
        require(preview or mode!='replace' or confirm,'Confirme a substituição integral da campanha.',409)
        rows={}
        missing_optional={}
        for t,items in data.items():
            require(isinstance(items,list),f'Categoria {t} inválida.')
            # Legacy files omit profile/performance fields. An identical legacy
            # record may be merged without erasing later metadata. Explicit null
            # or divergent values still conflict.
            if t in ('teams','results','players','referees'):
                fields={'teams':('colors','stadium','cash_cents'),'results':('performance',),'players':('contract_until',),'referees':('nationality',)}[t]
                for i in items:
                    missing_optional[(t,obj(i).get('id'))]=[k for k in fields if k not in i]
            rows[t]=[normalize(t,i) for i in items]
            require(len({r[0] for r in rows[t]})==len(rows[t]),f'IDs repetidos em {t}.')
        with transaction(path,True) as db:
            locked=honours.locked_snapshot(db) if mode=='merge' else {}
            old={t:db.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in TABLES}
            active=db.execute("SELECT count(*) FROM matches WHERE status='playing'").fetchone()[0]
            db.execute('SAVEPOINT imported')
            if mode=='replace':
                for t in reversed(TABLES): db.execute(f'DELETE FROM {t}')
            added={t:0 for t in rows}; skipped=added.copy()
            for t in TABLES:
                for r in rows.get(t,[]):
                    existing=db.execute(f'SELECT * FROM {t} WHERE id=?',(r[0],)).fetchone()
                    if existing:
                        d=load(existing['data']); d['id']=existing['id']
                        if t=='matches': d['version']=existing['version']
                        if t=='transfers': d['created_at']=existing['created_at']
                        normalized_existing=normalize(t,d)
                        fields=missing_optional.get((t,r[0]),[])
                        if fields:
                            i=COLS[t].index('data'); incoming=load(r[i]); stored=load(normalized_existing[i])
                            incoming.update({k:stored[k] for k in fields})
                            r=r[:i]+(dump(incoming),)+r[i+1:]
                        require(normalized_existing==r or equivalent(normalized_existing,r,t),f'Conflito em {t}: ID {r[0]}. Nenhum dado foi importado.',409)
                        skipped[t]+=1; continue
                    cols=','.join(COLS[t]); marks=','.join('?' for _ in r)
                    db.execute(f'INSERT INTO {t}({cols}) VALUES({marks})',r); added[t]+=1
            generated=history.backfill(db)
            history.check_links(db)
            check_references(db)
            after=honours.locked_snapshot(db)
            require(all(after.get(eid)==data for eid,data in locked.items()),'Importação alteraria edição encerrada; reabra antes de importar.',409)
            result={'scope':scope,'mode':mode,'preview':preview,'current':old,'active_matches':active,'incoming':{t:len(v) for t,v in rows.items()},'inserted':added,'skipped':skipped,'generated_results':generated}
            if preview: db.execute('ROLLBACK TO imported')
            elif any(added.values()) or generated or mode=='replace':
                # Separate read connection sees the committed state, before the transaction commits.
                name='before-import-'+datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')+'-'+uuid4().hex[:8]+'.sqlite3'
                folder=Path(path).parent/'backups'; folder.mkdir(parents=True,exist_ok=True)
                (folder/name).write_bytes(data_export.sqlite_backup(path)); result['backup']=name
            db.execute('RELEASE imported')
            return result
    except RuleError: raise
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,sqlite3.Error,UnicodeError) as e:
        raise RuleError('Arquivo inválido ou incompatível: '+str(e)[:450]) from e

def equivalent(a,b,t):
    i=COLS[t].index('data')
    return a[:i]==b[:i] and a[i+1:]==b[i+1:] and load(a[i])==load(b[i])
