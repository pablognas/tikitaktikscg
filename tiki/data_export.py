"""Exportação administrativa independente do motor de jogo."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
import sqlite3
from fastapi.responses import JSONResponse, Response
from .store import transaction, connect, all_data, load


def snapshot(path, scope):
    """Uma transação de leitura garante visão consistente de todas as tabelas."""
    with transaction(path) as db:
        data = {}
        for table in ('teams','players','referees','transfers','matches','competitions','editions','participations','competition_groups','group_moves','fixtures','results','honours','coaches'):
            if scope not in ('all',table):
                continue
            if table=='transfers':
                data[table]=[{'id':r['id'],'created_at':r['created_at'],**load(r['data'])} for r in db.execute('SELECT * FROM transfers ORDER BY id')]
            elif table=='matches':
                data[table]=[{'id':r['id'],'version':r['version'],**load(r['data'])} for r in db.execute('SELECT * FROM matches ORDER BY rowid')]
            else:
                data[table]=all_data(db,table)
                if table=='players':
                    for p in data[table]: p.setdefault('grid_cols',8)
        return {'schema_version':11,'api_version':'0.10.0-dev.11','exported_at':datetime.now(timezone.utc).isoformat(),'scope':scope,'administrative':True,'data':data}


def sqlite_backup(path):
    """Usa a API de backup do SQLite, segura com o servidor em funcionamento."""
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/'tiki.sqlite3'
        with closing(connect(path)) as src, closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
        return target.read_bytes()


def download(path, format, scope):
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    ext='sqlite3' if format=='sqlite' else 'json'
    headers={'Content-Disposition':f'attachment; filename="tiki-{scope}-{stamp}.{ext}"','Cache-Control':'no-store'}
    if format=='sqlite':
        return Response(sqlite_backup(path),media_type='application/vnd.sqlite3',headers=headers)
    return JSONResponse(snapshot(path,scope),headers=headers)
