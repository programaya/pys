"""Copias consistentes de SQLite e inspección segura de proyectos recuperables."""
from __future__ import annotations
import json
import logging
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

log = logging.getLogger(__name__)
FIELDS = ('name', 'application', 'source', 'metadata', 'status', 'transcript', 'script', 'narration', 'timeline', 'export_result', 'presentation')
DEFAULTS = {'application': '', 'source': '', 'metadata': '{}', 'status': 'Borrador', 'transcript': '[]', 'script': '', 'narration': '{}', 'timeline': '{}', 'export_result': '{}', 'presentation': '{}'}
JSON_TYPES = {'metadata': dict, 'transcript': list, 'narration': dict, 'timeline': dict, 'export_result': dict, 'presentation': dict}


def open_readonly(path: Path) -> sqlite3.Connection:
    """Abre una base existente sin permitir crearla ni modificarla."""
    if not path.is_file(): raise ValueError('La copia no existe o no es un archivo.')
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=10)
    db.execute('PRAGMA trusted_schema=OFF')
    return db


def backup_database(source: Path, destination: Path) -> Path:
    """Guarda una copia SQLite consistente y no sobrescribe archivos existentes.

    El archivo temporal, privado y situado en el destino, solo se publica después
    de comprobar su integridad. Se limpian únicamente temporales creados aquí.
    """
    if source.resolve() == destination.resolve() or destination.exists(): raise ValueError('El destino ya existe o coincide con la base original.')
    if not destination.parent.is_dir(): raise ValueError('La carpeta de destino no existe.')
    with closing(open_readonly(source)) as original:
        fd, name = tempfile.mkstemp(prefix='.programaya-backup-', suffix='.sqlite3', dir=destination.parent); os.close(fd); temp = Path(name)
        try:
            with closing(sqlite3.connect(temp)) as copy:
                original.backup(copy)
                if copy.execute('PRAGMA quick_check').fetchone()[0] != 'ok': raise ValueError('La copia no superó la comprobación de integridad.')
            os.link(temp, destination)
            log.info('Copia de seguridad SQLite creada correctamente')
        finally:
            temp.unlink(missing_ok=True)
    return destination


def list_projects(path: Path) -> list[dict]:
    """Lee proyectos de una copia sin alterarla; admite columnas de versiones previas."""
    db = open_readonly(path)
    try:
        if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok': raise ValueError('La copia de seguridad está dañada.')
        schema = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='projects'").fetchone()
        if not schema or not schema[0] or schema[0].lstrip().upper().startswith('CREATE VIRTUAL'): raise ValueError('La copia no contiene una tabla de proyectos compatible.')
        columns = {item[1] for item in db.execute('PRAGMA table_info(projects)')}
        if not {'id', 'name'} <= columns: raise ValueError('La copia tiene una estructura de proyectos incompatible.')
        selected = ['id'] + [field for field in FIELDS if field in columns]
        db.row_factory = sqlite3.Row
        result = []
        for row in db.execute('SELECT ' + ','.join(selected) + ' FROM projects ORDER BY id'):
            item = {**DEFAULTS, **dict(row)}
            if not isinstance(item['name'], str) or not item['name'].strip(): raise ValueError('Hay un proyecto con nombre inválido.')
            for field, expected in JSON_TYPES.items():
                try: parsed = json.loads(item[field])
                except (ValueError, TypeError): raise ValueError(f'El campo {field} de la copia no es válido.') from None
                if not isinstance(parsed, expected): raise ValueError(f'El campo {field} de la copia tiene un formato incompatible.')
            for field in FIELDS:
                if not isinstance(item[field], str): raise ValueError(f'El campo {field} no es texto válido.')
            result.append(item)
        version_schema = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='script_versions'").fetchone()
        if version_schema and version_schema[0] and not version_schema[0].lstrip().upper().startswith('CREATE VIRTUAL'):
            columns = {entry[1] for entry in db.execute('PRAGMA table_info(script_versions)')}
            if {'id', 'project_id', 'created', 'text'} <= columns:
                by_id = {item['id']: item for item in result}
                for version in db.execute('SELECT project_id, created, text FROM script_versions ORDER BY id'):
                    if version['project_id'] in by_id:
                        if not isinstance(version['created'], str) or not isinstance(version['text'], str):
                            raise ValueError('El historial de libreto de la copia tiene un formato inválido.')
                        by_id[version['project_id']].setdefault('_script_versions', []).append({'created': version['created'], 'text': version['text']})
        profile_schema = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='profiles'").fetchone()
        if profile_schema and profile_schema[0] and not profile_schema[0].lstrip().upper().startswith('CREATE VIRTUAL'):
            columns = {entry[1] for entry in db.execute('PRAGMA table_info(profiles)')}
            needed = {'name', 'logo', 'position', 'size', 'opacity'}
            if needed <= columns:
                profiles = {}
                for profile in db.execute('SELECT name,logo,position,size,opacity FROM profiles'):
                    info = dict(profile)
                    if (isinstance(info['name'], str) and info['name'].strip() and isinstance(info['logo'], str)
                            and info['position'] in ('top_left', 'top_right', 'bottom_left', 'bottom_right')
                            and isinstance(info['size'], int) and 5 <= info['size'] <= 40
                            and isinstance(info['opacity'], int) and 10 <= info['opacity'] <= 100):
                        profiles[info['name'].casefold()] = info
                for item in result:
                    item['_profile'] = profiles.get(item['application'].casefold())
        return result
    except sqlite3.DatabaseError as exc:
        raise ValueError('El archivo no es una copia SQLite válida de ProgramaYa Studio.') from exc
    finally: db.close()
