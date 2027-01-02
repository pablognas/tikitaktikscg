"""SQLite persistence; transaction boundaries belong to the global API."""
import os, sqlite3, json
from contextlib import contextmanager, closing
from pathlib import Path

class RuleError(Exception):
    def __init__(self, message, status=422):
        super().__init__(message); self.status = status

def require(condition, message, status=422):
    if not condition: raise RuleError(message, status)

def dump(value): return json.dumps(value, ensure_ascii=False, separators=(',', ':'))
def load(value): return json.loads(value)

def migrate_contract(data):
    """Replace legacy weeks without inferring a campaign year. Mutates the copy."""
    if 'contract_weeks' in data:
        old=data.pop('contract_weeks')
        require(old is None or type(old) is int and old>=0,'Contrato legado em semanas inválido.')
        data.setdefault('contract_until',None)
    return data

def connect(path):
    db = sqlite3.connect(path, timeout=15); db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON'); return db

def init(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS referees(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS teams(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS coaches(id TEXT PRIMARY KEY, team_id TEXT REFERENCES teams(id), data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS players(id TEXT PRIMARY KEY, team_id TEXT REFERENCES teams(id), data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS transfers(id INTEGER PRIMARY KEY, player_id TEXT NOT NULL, from_team TEXT REFERENCES teams(id), to_team TEXT REFERENCES teams(id), data TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS matches(id TEXT PRIMARY KEY, home TEXT NOT NULL REFERENCES teams(id), away TEXT NOT NULL REFERENCES teams(id), status TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS competitions(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS editions(id TEXT PRIMARY KEY, competition_id TEXT NOT NULL REFERENCES competitions(id), season TEXT NOT NULL, data TEXT NOT NULL, UNIQUE(competition_id,season));
        CREATE TABLE IF NOT EXISTS participations(id TEXT PRIMARY KEY, edition_id TEXT NOT NULL REFERENCES editions(id), team_id TEXT NOT NULL REFERENCES teams(id), data TEXT NOT NULL, UNIQUE(edition_id,team_id));
        CREATE TABLE IF NOT EXISTS competition_groups(id TEXT PRIMARY KEY, edition_id TEXT NOT NULL REFERENCES editions(id), name TEXT NOT NULL, visual_order INTEGER NOT NULL CHECK(visual_order>=0), data TEXT NOT NULL, UNIQUE(edition_id,name));
        CREATE TABLE IF NOT EXISTS group_moves(id TEXT PRIMARY KEY, participation_id TEXT NOT NULL REFERENCES participations(id), from_group_id TEXT REFERENCES competition_groups(id), to_group_id TEXT REFERENCES competition_groups(id), sequence INTEGER NOT NULL CHECK(sequence>0), data TEXT NOT NULL, UNIQUE(participation_id,sequence), CHECK(from_group_id IS NOT to_group_id));
        CREATE TABLE IF NOT EXISTS fixtures(id TEXT PRIMARY KEY, edition_id TEXT NOT NULL REFERENCES editions(id), home_team_id TEXT NOT NULL, away_team_id TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('scheduled','cancelled')), data TEXT NOT NULL, CHECK(home_team_id<>away_team_id), FOREIGN KEY(edition_id,home_team_id) REFERENCES participations(edition_id,team_id), FOREIGN KEY(edition_id,away_team_id) REFERENCES participations(edition_id,team_id));
        CREATE TABLE IF NOT EXISTS results(id TEXT PRIMARY KEY, fixture_id TEXT UNIQUE REFERENCES fixtures(id), edition_id TEXT REFERENCES editions(id), home_team_id TEXT NOT NULL REFERENCES teams(id), away_team_id TEXT NOT NULL REFERENCES teams(id), data TEXT NOT NULL, CHECK(home_team_id<>away_team_id), FOREIGN KEY(edition_id,home_team_id) REFERENCES participations(edition_id,team_id), FOREIGN KEY(edition_id,away_team_id) REFERENCES participations(edition_id,team_id));
        CREATE TABLE IF NOT EXISTS honours(id TEXT PRIMARY KEY, team_id TEXT NOT NULL REFERENCES teams(id), competition_id TEXT REFERENCES competitions(id), edition_id TEXT UNIQUE REFERENCES editions(id), data TEXT NOT NULL, FOREIGN KEY(edition_id,team_id) REFERENCES participations(edition_id,team_id));
        CREATE UNIQUE INDEX IF NOT EXISTS results_match_unique ON results(json_extract(data,'$.match_id')) WHERE json_extract(data,'$.match_id') IS NOT NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS matches_fixture_unique ON matches(json_extract(data,'$.fixture_id')) WHERE json_extract(data,'$.fixture_id') IS NOT NULL AND status!='cancelled';
        CREATE INDEX IF NOT EXISTS results_edition ON results(edition_id);
        CREATE INDEX IF NOT EXISTS fixtures_edition ON fixtures(edition_id);
        CREATE INDEX IF NOT EXISTS groups_edition ON competition_groups(edition_id);
        CREATE INDEX IF NOT EXISTS players_team ON players(team_id);
        CREATE INDEX IF NOT EXISTS matches_status ON matches(status);
        ''')
        # Transferências são registros históricos, não vínculos com o cadastro vivo.
        # Migração atômica do esquema v0.8; mantém IDs, datas e dados originais.
        db.execute('BEGIN IMMEDIATE')
        try:
            if any(r['table']=='players' for r in db.execute('PRAGMA foreign_key_list(transfers)')):
                db.execute('''CREATE TABLE transfers_dev01(id INTEGER PRIMARY KEY, player_id TEXT NOT NULL, from_team TEXT REFERENCES teams(id), to_team TEXT REFERENCES teams(id), data TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
                db.execute('INSERT INTO transfers_dev01 SELECT id,player_id,from_team,to_team,data,created_at FROM transfers')
                db.execute('DROP TABLE transfers')
                db.execute('ALTER TABLE transfers_dev01 RENAME TO transfers')
            # dev.14: replace the live player field and legacy transfer metadata.
            # Historical match snapshots are immutable; import validates them via a copy.
            for table in ('players','transfers'):
                for row in db.execute(f'SELECT id,data FROM {table}').fetchall():
                    data=load(row['data']); before=data.copy()
                    migrate_contract(data)
                    if table=='players': data.setdefault('contract_until',None)
                    if data!=before: db.execute(f'UPDATE {table} SET data=? WHERE id=?',(dump(data),row['id']))
            # dev.11: unknown referee nationality.
            for table,field in (('referees','nationality'),):
                for row in db.execute(f'SELECT id,data FROM {table}').fetchall():
                    data=load(row['data'])
                    if field not in data:
                        data[field]=None
                        db.execute(f'UPDATE {table} SET data=? WHERE id=?',(dump(data),row['id']))
            # dev.08: optional club profile fields and historical usage metadata.
            for row in db.execute('SELECT id,data FROM teams').fetchall():
                data=load(row['data']); changed=False
                for k,v in {'colors':[],'stadium':None,'cash_cents':None}.items():
                    if k not in data: data[k]=v; changed=True
                if changed: db.execute('UPDATE teams SET data=? WHERE id=?',(dump(data),row['id']))
            for row in db.execute('SELECT id,data FROM results').fetchall():
                data=load(row['data'])
                if 'performance' not in data:
                    data['performance']=None
                    db.execute('UPDATE results SET data=? WHERE id=?',(dump(data),row['id']))
            # dev.04.1: optional historical lineups inside the existing result JSON.
            for row in db.execute('SELECT id,data FROM results').fetchall():
                data=load(row['data'])
                if 'lineups' not in data:
                    data['lineups']={side:{'starters':None,'reserves':None} for side in ('home','away')}
                    db.execute('UPDATE results SET data=? WHERE id=?',(dump(data),row['id']))
            # dev.06: default ordering for existing editions; no stored standings.
            from .competitions import DEFAULT_TIE_BREAKERS
            for row in db.execute('SELECT id,data FROM editions').fetchall():
                data=load(row['data'])
                if 'tie_breakers' not in data:
                    data['tie_breakers']=DEFAULT_TIE_BREAKERS.copy()
                    db.execute('UPDATE editions SET data=? WHERE id=?',(dump(data),row['id']))
            db.commit()
        except BaseException:
            db.rollback(); raise

@contextmanager
def transaction(path, write=False):
    db=connect(path)
    try:
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield db
        db.commit()
    except BaseException:
        db.rollback(); raise
    finally: db.close()

def one(db, table, id):
    row=db.execute(f'SELECT data FROM {table} WHERE id=?',(id,)).fetchone()
    require(row is not None, f'{table}: ID inexistente: {id}',404)
    return load(row['data'])

def all_data(db,table): return [load(r['data']) for r in db.execute(f'SELECT data FROM {table} ORDER BY id')]


def edition_open(db,eid):
    if eid is not None:
        require(not db.execute("SELECT 1 FROM honours WHERE edition_id=? AND json_extract(data,'$.origin')='confirmed' AND json_extract(data,'$.withdrawn')=0",(eid,)).fetchone(),'Edição encerrada. Reabra-a explicitamente antes de alterar os registros.',409)
