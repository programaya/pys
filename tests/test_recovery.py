"""Pruebas de copia, recuperación no destructiva y diagnóstico local."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from app.services.diagnostics.checks import report
from app.services.recovery.backups import backup_database, list_projects
from app.store import Store


class RecoveryTest(unittest.TestCase):
    def test_backup_and_restore_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); store = Store(root / 'active.sqlite3'); ident = store.create('Tutorial', 'ProgramaYa')
            store.save_profile(None, 'ProgramaYa', str(root / 'logo.png'), 'bottom_right', 20, 80)
            store.update(ident, script='Hola mundo', transcript=[{'start': 0, 'end': 1, 'text': 'Hola'}], timeline={'offset': 1})
            store.save_script_version(ident, 'Versión antigua')
            duplicate = store.duplicate(store.get(ident))
            self.assertEqual(store.list_script_versions(duplicate)[0]['text'], 'Versión antigua')
            store.delete(duplicate)
            backup = root / 'backup.sqlite3'; backup_database(store.path, backup)
            store.update(ident, script='Texto posterior')
            restored = list_projects(backup)
            self.assertEqual(restored[0]['script'], 'Hola mundo')
            restored_id = store.recover(restored[0])
            self.assertEqual(store.get(ident)['script'], 'Texto posterior')
            self.assertEqual(store.get(restored_id)['script'], 'Hola mundo')
            self.assertEqual(store.list_script_versions(restored_id)[0]['text'], 'Versión antigua')
            self.assertEqual(json.loads(store.get(restored_id)['timeline']), {'offset': 1})
            self.assertEqual(restored[0]['_profile']['name'], 'ProgramaYa')
            self.assertEqual(store.profile_for('ProgramaYa')['logo'], str(root / 'logo.png'))
            other = Store(root / 'other.sqlite3')
            recovered_in_other = other.recover(restored[0])
            self.assertEqual(other.get(recovered_in_other)['application'], 'ProgramaYa')
            self.assertEqual(other.profile_for('ProgramaYa')['logo'], str(root / 'logo.png'))
            other.db.close()
            before = backup.read_bytes()
            with self.assertRaises(ValueError): backup_database(store.path, backup)
            self.assertEqual(before, backup.read_bytes())
            store.db.close()

    def test_invalid_backups_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'broken.sqlite3'; path.write_bytes(b'not a database')
            with self.assertRaises(ValueError): list_projects(path)
            db = sqlite3.connect(path.with_name('fake.sqlite3')); db.execute('CREATE TABLE projects (id INTEGER, name TEXT, transcript TEXT)'); db.execute("INSERT INTO projects VALUES (1, 'Prueba', 'INVALID')"); db.commit(); db.close()
            with self.assertRaises(ValueError): list_projects(path.with_name('fake.sqlite3'))

    def test_report_does_not_expose_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = report(Path(tmp)); self.assertIn('Python:', result); self.assertIn('ffprobe:', result); self.assertIn('no comprueba conexiones externas', result)
