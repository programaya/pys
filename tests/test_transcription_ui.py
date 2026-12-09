"""Comprueba que la interfaz siga activa mientras transcribe un proceso externo."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
from app.store import Store
from app.ui.script_dialog import ScriptDialog


class TranscriptionUiTest(unittest.TestCase):
    def test_local_missing_model_keeps_ui_responsive(self):
        """Una carga fallida no bloquea Qt ni altera la transcripción guardada."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'video.mkv'; source.write_bytes(b'prueba')
            store = Store(Path(tmp) / 'test.sqlite')
            ident = store.create('Prueba')
            store.update(ident, source=str(source), metadata={'streams': [{'codec_type': 'audio'}]})
            dialog = ScriptDialog(store, ident)
            dialog.models.addItem('modelo inexistente', 'modelo-inexistente')
            dialog.models.setCurrentIndex(dialog.models.count()-1)
            errors = []; heartbeats = []
            def choose_local(box):
                next(button for button in box.buttons() if button.text() == 'Solo modelo descargado').click()
                return 0
            with patch.object(QMessageBox, 'exec', choose_local), patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start()
                self.assertIsNotNone(dialog.process)
                ticker = QTimer(); ticker.setInterval(10); ticker.timeout.connect(lambda: heartbeats.append(1)); ticker.start()
                check = QTimer(); check.setInterval(20); check.timeout.connect(lambda: app.quit() if dialog.process is None else None); check.start()
                QTimer.singleShot(15000, app.quit); app.exec(); ticker.stop(); check.stop()
            self.assertIsNone(dialog.process)
            self.assertTrue(heartbeats)
            self.assertTrue(errors)
            self.assertEqual(store.get(ident)['transcript'], '[]')
            dialog.close(); store.db.close()
