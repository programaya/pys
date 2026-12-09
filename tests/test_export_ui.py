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
            dialog = ExportDialog(store, ident); dialog.destination.setText(str(output)); dialog.intro_enabled.setChecked(True); dialog.intro_text.setText('Inicio'); dialog.card_media['intro']['video'].setText(str(video)); dialog.intro_duration.setValue(1); dialog.title_enabled.setChecked(True); dialog.title_text.setText('Título'); dialog.title_color.setCurrentIndex(dialog.title_color.findData('yellow')); dialog.title_duration.setValue(1); errors = []
            with patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start(); timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.process is None else None); timer.start()
                QTimer.singleShot(15000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(dialog.process); self.assertEqual(errors, []); self.assertTrue(output.exists())
            self.assertEqual(store.get(ident)['status'], 'Exportado'); self.assertEqual(json.loads(store.get(ident)['export_result'])['path'], str(output))
            self.assertEqual(json.loads(store.get(ident)['presentation'])['intro_text'], 'Inicio')
            self.assertAlmostEqual(json.loads(store.get(ident)['export_result'])['duration'], 4, delta=.3)
            dialog.close(); dialog = ExportDialog(store, ident)
            self.assertEqual(dialog.card_media['intro']['video'].text(), str(video)); self.assertTrue(dialog.title_enabled.isChecked()); self.assertEqual(dialog.title_text.text(), 'Título'); self.assertEqual(dialog.title_color.currentData(), 'yellow'); self.assertEqual(dialog.title_duration.value(), 1)
            dialog.close(); store.db.close()

    def test_selecting_image_activates_intro_and_exports_it(self):
        """Elegir una imagen activa la pantalla sin depender de una casilla separada."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); video = root / 'video.mkv'; voice = root / 'voice.wav'; image = root / 'image.bmp'; output = root / 'final.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=blue:size=160x90:rate=10:duration=2', '-c:v', 'mpeg4', str(video)], check=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=duration=0.5', str(voice)], check=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:size=160x90', '-frames:v', '1', '-threads', '1', str(image)], check=True)
            store = Store(root / 'db'); ident = store.create('Video'); store.update(ident, source=str(video), metadata={'format': {'duration': '2'}}, narration={'path': str(voice)})
            dialog = ExportDialog(store, ident); dialog.destination.setText(str(output))
            with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(image), '')):
                dialog.choose_card_media(dialog.card_media['intro']['image'], 'image', 'intro')
            self.assertTrue(dialog.intro_enabled.isChecked())
            with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(image), '')):
                dialog.choose_card_media(dialog.card_media['outro']['image'], 'image', 'outro')
            self.assertTrue(dialog.outro_enabled.isChecked()); dialog.outro_enabled.setChecked(False)
            dialog.intro_text.clear(); dialog.intro_duration.setValue(1)
            errors = []
            with patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start(); timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.process is None else None); timer.start()
                QTimer.singleShot(15000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(dialog.process); self.assertEqual(errors, []); self.assertTrue(output.exists())
            frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.5', '-i', str(output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
            self.assertGreater(frame[0], 180); self.assertLess(frame[2], 80)
            dialog.close(); store.db.close()

    def test_legacy_image_selection_reactivates_screen(self):
        """Recupera selecciones guardadas antes de activar la pantalla automáticamente."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); store = Store(root / 'db'); ident = store.create('Video')
            store.update(ident, presentation={'outro_enabled': False, 'outro_image': '/tmp/imagen.bmp'})
            dialog = ExportDialog(store, ident)
            self.assertTrue(dialog.outro_enabled.isChecked())
            self.assertEqual(dialog.card_media['outro']['image'].text(), '/tmp/imagen.bmp')
            dialog.close()
            store.update(ident, presentation={'card_activation_version': 1, 'outro_enabled': False, 'outro_image': '/tmp/imagen.bmp'})
            dialog = ExportDialog(store, ident)
            self.assertFalse(dialog.outro_enabled.isChecked())
            dialog.close(); store.db.close(); app.processEvents()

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
