"""Pruebas de marcas, ortografía, proveedores y persistencia del editor."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from app.services.script import estimate, pause_marker, scene_marker
from app.services.spelling import SpellChecker
from app.services.ai.providers import OllamaProvider, OpenAIProvider
from app.store import Store
from app.ui.ai_dialog import AiDialog
from app.ui.script_dialog import ScriptDialog


class ScriptFeaturesTest(unittest.TestCase):
    def test_manual_versions_are_isolated_and_survive_reopen(self):
        """Las versiones persisten y no se mezclan entre proyectos."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'db'; store = Store(db); first = store.create('Uno'); second = store.create('Dos')
            dialog = ScriptDialog(store, first); dialog.script.setPlainText('Primera versión'); dialog.save_version()
            dialog.script.setPlainText('Segunda versión'); dialog.save_version(); dialog.close()
            self.assertEqual([v['text'] for v in store.list_script_versions(first)], ['Segunda versión', 'Primera versión'])
            self.assertEqual(store.list_script_versions(second), [])
            store.db.close(); store = Store(db)
            self.assertEqual(len(store.list_script_versions(first)), 2)
            store.delete(first)
            self.assertEqual(store.db.execute('SELECT count(*) FROM script_versions').fetchone()[0], 0)
            store.db.close()

    def test_export_never_overwrites_existing_file(self):
        """Una exportación TXT conserva archivos preexistentes y crea destinos nuevos."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); existing = root / 'original.txt'; existing.write_text('original', encoding='utf-8')
            store = Store(root / 'db'); ident = store.create('Tutorial'); dialog = ScriptDialog(store, ident)
            dialog.script.setPlainText('nuevo')
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(existing), '')), patch.object(QMessageBox, 'warning') as warning:
                dialog.export_txt(); warning.assert_called_once()
            self.assertEqual(existing.read_text(encoding='utf-8'), 'original')
            new = root / 'nuevo.txt'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(new), '')):
                dialog.export_txt()
            self.assertEqual(new.read_text(encoding='utf-8'), 'nuevo')
            dialog.close(); store.db.close()

    def test_script_save_indicator_tracks_persistence(self):
        """El indicador solo confirma el guardado después de escribir SQLite."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'db'); ident = store.create('Tutorial')
            dialog = ScriptDialog(store, ident); dialog.script.setPlainText('Texto de prueba')
            self.assertEqual(dialog.save_status.text(), 'Cambios sin guardar')
            dialog.save_script()
            self.assertEqual(dialog.save_status.text(), 'Guardado')
            self.assertEqual(store.get(ident)['script'], 'Texto de prueba')
            dialog.close(); store.db.close()
    def test_markers_and_estimate(self):
        self.assertEqual(estimate(f'{scene_marker("Inicio")}\nhola mundo {pause_marker(3)}'), (2, 2 * 60 / 130 + 3))
        with self.assertRaises(ValueError): scene_marker('uno]\ndos')
        with self.assertRaises(ValueError): pause_marker(0)

    def test_spellcheck_when_available(self):
        try: checker = SpellChecker()
        except (RuntimeError, OSError): self.skipTest('No hay diccionario es_AR disponible')
        try:
            self.assertTrue(checker.check('hola'))
            self.assertFalse(checker.check('holaa'))
            self.assertIn('hola', checker.suggest('holaa'))
        finally: checker.close()

    def test_providers_construct_private_requests(self):
        with patch('app.services.ai.providers.post_json', return_value={'response': 'Texto'}) as post:
            self.assertEqual(OllamaProvider('modelo').improve('Original'), 'Texto')
            self.assertTrue(post.call_args.kwargs['local'])
            self.assertIn('Original', post.call_args.args[1]['prompt'])
        with patch('app.services.ai.providers.post_json', return_value={'choices': [{'message': {'content': 'Listo'}}]}) as post:
            self.assertEqual(OpenAIProvider('modelo', 'clave').improve('Original'), 'Listo')
            self.assertEqual(post.call_args.args[2]['Authorization'], 'Bearer clave')

    def test_preserve_markers_and_persist_libreto(self):
        app = QApplication.instance() or QApplication([])
        text = '[ESCENA: Inicio]\nholaa [PAUSA: 2 s]'
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'db'); ident = store.create('Prueba')
            dialog = ScriptDialog(store, ident); dialog.script.setPlainText(text); dialog.save_script(); dialog.close()
            reopened = ScriptDialog(store, ident)
            self.assertEqual(reopened.script.toPlainText(), text)
            ai = AiDialog(text); ai.output.setPlainText('hola')
            with patch.object(QMessageBox, 'warning') as warning:
                ai.apply(); warning.assert_called_once()
            self.assertIsNone(ai.accepted_text)
            ai.output.setPlainText('[ESCENA: Inicio]\nhola [PAUSA: 2 s]'); ai.apply()
            self.assertEqual(ai.accepted_text, '[ESCENA: Inicio]\nhola [PAUSA: 2 s]')
            reopened.close(); store.db.close()
