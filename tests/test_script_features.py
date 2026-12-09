"""Pruebas de marcas, ortografía, proveedores y persistencia del editor."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QMessageBox
from app.services.script import estimate, pause_marker, scene_marker
from app.services.spelling import SpellChecker
from app.services.ai.providers import OllamaProvider, OpenAIProvider
from app.store import Store
from app.ui.ai_dialog import AiDialog
from app.ui.script_dialog import ScriptDialog


class ScriptFeaturesTest(unittest.TestCase):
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
