"""Persistencia local de proyectos; el archivo fuente nunca se copia ni elimina."""
from __future__ import annotations
import json
import os
import sqlite3
from pathlib import Path


def data_dir() -> Path:
    """Devuelve y crea el directorio de datos del usuario."""
    configured = os.environ.get('PROGRAMAYA_DATA_DIR')
    root = Path(configured).expanduser() if configured else Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share')) / 'programaya-studio'
    root.mkdir(parents=True, exist_ok=True)
    return root


def project_dir(project_id: int) -> Path | None:
    """Prepara carpetas estables por ID si se configuró el directorio de proyectos."""
    configured = os.environ.get('PROGRAMAYA_PROJECTS_DIR')
    if not configured:
        return None
    if project_id <= 0:
        raise ValueError('ID de proyecto inválido.')
    root = Path(configured).expanduser() / f'proyecto-{project_id:06d}'
    for name in ('materiales', 'audio', 'subtitulos', 'videos-terminados'):
        (root / name).mkdir(parents=True, exist_ok=True)
    return root


class Store:
    """Repositorio SQLite; cada operación se confirma de forma transaccional."""
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or data_dir() / 'projects.sqlite3').resolve()
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('''CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, application TEXT NOT NULL DEFAULT '',
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, modified TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            source TEXT NOT NULL DEFAULT '', metadata TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'Borrador')''')
        columns = {row['name'] for row in self.db.execute('PRAGMA table_info(projects)')}
        for name, default in [('transcript', '[]'), ('script', ''), ('narration', '{}'), ('timeline', '{}'), ('export_result', '{}'), ('presentation', '{}')]:
            if name not in columns:
                self.db.execute(f"ALTER TABLE projects ADD COLUMN {name} TEXT NOT NULL DEFAULT '{default}'")
        self.db.execute("CREATE TABLE IF NOT EXISTS profiles (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, logo TEXT NOT NULL DEFAULT '', position TEXT NOT NULL DEFAULT 'bottom_right', size INTEGER NOT NULL DEFAULT 20, opacity INTEGER NOT NULL DEFAULT 80)")
        self.db.execute('CREATE TABLE IF NOT EXISTS script_versions (id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, text TEXT NOT NULL)')
        self.db.commit()

    def save_script_version(self, project_id: int, text: str) -> int:
        """Guarda una versión manual sin alterar el libreto actual."""
        if not text.strip(): raise ValueError('El libreto está vacío.')
        with self.db:
            self.get(project_id)
            return self.db.execute('INSERT INTO script_versions(project_id, text) VALUES (?, ?)', (project_id, text)).lastrowid

    def list_script_versions(self, project_id: int) -> list[sqlite3.Row]:
        """Devuelve las versiones manuales, de la más reciente a la más antigua."""
        self.get(project_id)
        return self.db.execute('SELECT id, created, text FROM script_versions WHERE project_id=? ORDER BY id DESC', (project_id,)).fetchall()

    def list_profiles(self) -> list[sqlite3.Row]:
        """Lista perfiles de identidad por nombre."""
        return self.db.execute('SELECT * FROM profiles ORDER BY name COLLATE NOCASE').fetchall()

    def profile_for(self, application: str) -> sqlite3.Row | None:
        """Busca el perfil asociado por nombre, sin distinción de mayúsculas."""
        return self.db.execute('SELECT * FROM profiles WHERE name = ? COLLATE NOCASE', (application.strip(),)).fetchone()

    def save_profile(self, profile_id: int | None, name: str, logo: str, position: str, size: int, opacity: int) -> int:
        """Guarda un perfil y actualiza las asociaciones al cambiar su nombre."""
        name = name.strip()
        if not name or len(name) > 100: raise ValueError('Indicá un nombre de perfil de hasta 100 caracteres.')
        if position not in ('top_left', 'top_right', 'bottom_left', 'bottom_right') or not 5 <= size <= 40 or not 10 <= opacity <= 100:
            raise ValueError('Configuración de marca de agua inválida.')
        with self.db:
            if profile_id is None:
                return self.db.execute('INSERT INTO profiles(name,logo,position,size,opacity) VALUES (?,?,?,?,?)', (name,logo,position,size,opacity)).lastrowid
            old = self.db.execute('SELECT name FROM profiles WHERE id=?', (profile_id,)).fetchone()
            if old is None: raise ValueError('El perfil ya no existe.')
            self.db.execute('UPDATE profiles SET name=?,logo=?,position=?,size=?,opacity=? WHERE id=?', (name,logo,position,size,opacity,profile_id))
            self.db.execute('UPDATE projects SET application=? WHERE application=? COLLATE NOCASE', (name, old['name']))
            return profile_id

    def delete_profile(self, profile_id: int) -> None:
        """Borra solamente el perfil; conserva el nombre en proyectos y el logo."""
        with self.db: self.db.execute('DELETE FROM profiles WHERE id=?', (profile_id,))

    def get(self, project_id: int) -> sqlite3.Row:
        """Devuelve el proyecto por ID; falla si ya no existe."""
        row = self.db.execute('SELECT * FROM projects WHERE id=?', (project_id,)).fetchone()
        if row is None:
            raise ValueError('El proyecto ya no existe.')
        return row

    def list(self) -> list[sqlite3.Row]:
        """Lista proyectos por modificación más reciente."""
        return self.db.execute('SELECT * FROM projects ORDER BY modified DESC, id DESC').fetchall()

    def create(self, name: str, application: str = '') -> int:
        """Crea un proyecto y devuelve su identificador."""
        with self.db:
            ident = self.db.execute('INSERT INTO projects(name, application) VALUES (?,?)', (name, application)).lastrowid
            project_dir(ident)
            return ident

    def update(self, project_id: int, **values: object) -> None:
        """Actualiza campos permitidos y registra la fecha de modificación."""
        allowed = {'name', 'application', 'source', 'metadata', 'status', 'transcript', 'script', 'narration', 'timeline', 'export_result', 'presentation'}
        if not values or not set(values) <= allowed:
            raise ValueError('Campos de proyecto inválidos')
        for key in ('metadata', 'transcript', 'narration', 'timeline', 'export_result', 'presentation'):
            if isinstance(values.get(key), (dict, list)):
                values[key] = json.dumps(values[key], ensure_ascii=False)
        fields = ', '.join(f'{key}=?' for key in values)
        with self.db:
            self.db.execute(f'UPDATE projects SET {fields}, modified=CURRENT_TIMESTAMP WHERE id=?', (*values.values(), project_id))

    def recover(self, project: dict) -> int:
        """Inserta una copia de un proyecto inspeccionado, sin reemplazar otros."""
        from app.services.recovery.backups import FIELDS
        values = [project[field] for field in FIELDS]
        values[0] = values[0] + ' (recuperado)'
        placeholders = ','.join('?' for _ in FIELDS)
        with self.db:
            profile = project.get('_profile')
            if profile and not self.profile_for(profile['name']):
                self.db.execute('INSERT INTO profiles(name,logo,position,size,opacity) VALUES (?,?,?,?,?)', tuple(profile[field] for field in ('name','logo','position','size','opacity')))
            ident = self.db.execute(f"INSERT INTO projects ({','.join(FIELDS)}) VALUES ({placeholders})", values).lastrowid
            for version in project.get('_script_versions', []):
                if not isinstance(version, dict) or not isinstance(version.get('created'), str) or not isinstance(version.get('text'), str):
                    raise ValueError('El historial de libreto recuperado no es válido.')
                self.db.execute('INSERT INTO script_versions(project_id, created, text) VALUES (?, ?, ?)', (ident, version['created'], version['text']))
            project_dir(ident)
            return ident

    def delete(self, project_id: int) -> None:
        """Elimina únicamente el registro; no elimina los archivos externos."""
        with self.db:
            self.db.execute('DELETE FROM script_versions WHERE project_id=?', (project_id,))
            self.db.execute('DELETE FROM projects WHERE id=?', (project_id,))

    def duplicate(self, row: sqlite3.Row) -> int:
        """Duplica los metadatos y mantiene la referencia al original."""
        ident = self.create(row['name'] + ' (copia)', row['application'])
        self.update(ident, source=row['source'], metadata=row['metadata'], status=row['status'], transcript=row['transcript'], script=row['script'], narration=row['narration'], timeline=row['timeline'], export_result=row['export_result'], presentation=row['presentation'])
        with self.db:
            self.db.execute('INSERT INTO script_versions(project_id, created, text) SELECT ?, created, text FROM script_versions WHERE project_id=? ORDER BY id', (ident, row['id']))
        return ident
