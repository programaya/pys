"""Prueba la exportación asíncrona y el guardado de estado desde Qt."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from app.store import Store
from app.ui.export_dialog import ExportDialog

class ExportUiTest(unittest.TestCase):
    def test_export_async_and_persist(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); video = root/'video.mkv'; voice = root/'voice.wav'; output = root/'final.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=160x90:rate=10:duration=2','-c:v','mpeg4',str(video)],check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=0.5',str(voice)],check=True)
            store = Store(root/'db'); ident = store.create('Video'); store.update(ident, source=str(video), metadata={'format': {'duration':'2'}}, narration={'path':str(voice)})
            dialog = ExportDialog(store, ident); dialog.destination.setText(str(output)); dialog.intro_enabled.setChecked(True); dialog.intro_text.setText('Inicio'); dialog.intro_duration.setValue(1); errors = []
            with patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start(); timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.process is None else None); timer.start()
                QTimer.singleShot(15000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(dialog.process); self.assertEqual(errors, []); self.assertTrue(output.exists())
            self.assertEqual(store.get(ident)['status'], 'Exportado'); self.assertEqual(json.loads(store.get(ident)['export_result'])['path'], str(output))
            self.assertEqual(json.loads(store.get(ident)['presentation'])['intro_text'], 'Inicio')
            self.assertAlmostEqual(json.loads(store.get(ident)['export_result'])['duration'], 3, delta=.3)
            dialog.close(); store.db.close()

    def test_music_selection_volume_and_removal_persist(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); music = root / 'tema.wav'; music.touch()
            store = Store(root / 'db'); ident = store.create('Video')
            dialog = ExportDialog(store, ident)
            with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(music), '')):
                dialog.choose_music()
            dialog.music_volume.setValue(15)
            dialog.close()
            dialog = ExportDialog(store, ident)
            self.assertEqual(dialog.music_path.text(), str(music))
            self.assertEqual(dialog.music_volume.value(), 15)
            dialog.clear_music()
            self.assertEqual(json.loads(store.get(ident)['presentation'])['music_path'], '')
            dialog.close(); store.db.close(); app.processEvents()
