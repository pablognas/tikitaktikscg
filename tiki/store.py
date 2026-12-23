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

def connect(path):
    db = sqlite3.connect(path, timeout=15); db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON'); return db

def init(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS referees(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS teams(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS players(id TEXT PRIMARY KEY, team_id TEXT REFERENCES teams(id), data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS transfers(id INTEGER PRIMARY KEY, player_id TEXT NOT NULL, from_team TEXT REFERENCES teams(id), to_team TEXT REFERENCES teams(id), data TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS matches(id TEXT PRIMARY KEY, home TEXT NOT NULL REFERENCES teams(id), away TEXT NOT NULL REFERENCES teams(id), status TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL);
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
