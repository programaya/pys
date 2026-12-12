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
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QMessageBox, QWidget
from app.store import Store
from app.ui.export_dialog import ExportDialog
from app.ui.theme import stylesheet

class ExportUiTest(unittest.TestCase):
    def test_export_sections_remain_legible_with_dark_system_palette(self):
        """El formulario mantiene fondo claro y texto oscuro con tema oscuro."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            dialog = ExportDialog(store, ident)
            palette = dialog.palette(); palette.setColor(QPalette.ColorRole.Window, QColor('#333333')); palette.setColor(QPalette.ColorRole.WindowText, QColor('white')); dialog.setPalette(palette)
            dialog.setStyleSheet(stylesheet()); dialog.show(); app.processEvents()
            sections = dialog.findChildren(QWidget, 'exportSection')
            self.assertEqual(len(sections), 4)
            section = next(item for item in sections if item.isVisible())
            self.assertEqual(section.grab().toImage().pixelColor(section.width() - 10, section.height() - 10).name(), '#ffffff')
            label = next(item for item in section.findChildren(QLabel) if item.text() == 'Destino MP4:')
            self.assertEqual(label.palette().color(QPalette.ColorRole.WindowText).name(), '#1e293b')
            dialog.close(); store.db.close()

    def test_export_review_and_player_failure(self):
        """El resumen refleja opciones y comunica fallas al abrir el reproductor."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            dialog = ExportDialog(store, ident)
            dialog.subtitles.setCurrentIndex(dialog.subtitles.findData('burn'))
            self.assertIn('No hay subtítulos cargados', dialog.review.text())
            dialog.intro_enabled.setChecked(True); dialog.music_path.setText('/musica.wav')
            self.assertIn('introducción', dialog.review.text()); self.assertIn('música', dialog.review.text())
            dialog.last_path = '/video.mp4'
            with patch('app.ui.export_dialog.QDesktopServices.openUrl', return_value=False), patch.object(QMessageBox, 'warning') as warning:
                dialog.open_video()
            warning.assert_called_once()
            dialog.close(); store.db.close(); app.processEvents()

    def test_reports_missing_active_files_before_export(self):
        """Enumera archivos faltantes sin iniciar el proceso de exportación."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); store = Store(root / 'db'); ident = store.create('Video')
            store.update(ident, source=str(root / 'ausente.mkv'), narration={'path': str(root / 'ausente.wav')})
            dialog = ExportDialog(store, ident); dialog.destination.setText(str(root / 'salida.mp4'))
            dialog.music_path.setText(str(root / 'musica.wav'))
            dialog.intro_enabled.setChecked(True); dialog.card_media['intro']['image'].setText(str(root / 'intro.png'))
            dialog.outro_enabled.setChecked(False); dialog.card_media['outro']['image'].setText(str(root / 'inactiva.png'))
            with patch.object(QMessageBox, 'warning') as warning:
                dialog.start()
            message = warning.call_args.args[2]
            for name in ('ausente.mkv', 'ausente.wav', 'musica.wav', 'intro.png'):
                self.assertIn(name, message)
            self.assertNotIn('inactiva.png', message)
            self.assertIsNone(dialog.process)
            dialog.close(); store.db.close(); app.processEvents()

    def test_final_preview_uses_temporary_output_without_export_status(self):
        """Procesa la vista previa real sin pedir destino ni registrar exportación."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); video = root / 'video.mkv'; voice = root / 'voice.wav'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=size=160x90:rate=10:duration=2', '-c:v', 'mpeg4', str(video)], check=True)
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=duration=0.5', str(voice)], check=True)
            store = Store(root / 'db'); ident = store.create('Video')
            store.update(ident, source=str(video), metadata={'format': {'duration': '2'}}, narration={'path': str(voice)})
            before = store.get(ident); dialog = ExportDialog(store, ident); errors = []
            with patch('app.ui.export_dialog.QDesktopServices.openUrl', return_value=True) as opened, patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start_preview(); timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.process is None else None); timer.start()
                QTimer.singleShot(15000, app.quit); app.exec(); timer.stop()
                self.assertIsNone(dialog.process); self.assertEqual(errors, []); self.assertTrue(Path(dialog.last_path).is_file()); opened.assert_called_once()
                self.assertEqual(store.get(ident)['status'], before['status']); self.assertEqual(store.get(ident)['export_result'], before['export_result'])
                self.assertTrue(dialog.play_btn.isEnabled()); self.assertFalse(dialog.folder_btn.isEnabled())
            dialog.preview_dir.cleanup(); dialog.close(); store.db.close()

    def test_export_async_and_persist(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); video = root/'video.mkv'; voice = root/'voice.wav'; output = root/'final.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=160x90:rate=10:duration=2','-c:v','mpeg4',str(video)],check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=0.5',str(voice)],check=True)
            store = Store(root/'db'); ident = store.create('Video'); store.update(ident, source=str(video), metadata={'format': {'duration':'2'}}, narration={'path':str(voice)}, timeline={'annotations': [{'kind': 'pointer', 'color': 'white', 'start': .2, 'end': 1.2, 'x': 20, 'y': 20, 'width': 20, 'height': 30}]})
            dialog = ExportDialog(store, ident); dialog.destination.setText(str(output)); dialog.intro_enabled.setChecked(True); dialog.intro_text.setText('Inicio'); dialog.card_media['intro']['video'].setText(str(video)); dialog.intro_duration.setValue(1); errors = []
            with patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start(); timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.process is None else None); timer.start()
                QTimer.singleShot(15000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(dialog.process); self.assertEqual(errors, []); self.assertTrue(output.exists())
            self.assertEqual(store.get(ident)['status'], 'Exportado'); self.assertEqual(json.loads(store.get(ident)['export_result'])['path'], str(output))
            self.assertEqual(json.loads(store.get(ident)['presentation'])['intro_text'], 'Inicio')
            self.assertAlmostEqual(json.loads(store.get(ident)['export_result'])['duration'], 4, delta=.3)
            dialog.close(); dialog = ExportDialog(store, ident)
            self.assertEqual(dialog.card_media['intro']['video'].text(), str(video))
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
            dialog.music_fade.setValue(1.5)
            dialog.close()
            dialog = ExportDialog(store, ident)
            self.assertEqual(dialog.music_path.text(), str(music))
            self.assertEqual(dialog.music_volume.value(), 15)
            self.assertEqual(dialog.music_fade.value(), 1.5)
            dialog.clear_music()
            self.assertEqual(json.loads(store.get(ident)['presentation'])['music_path'], '')
            dialog.close(); store.db.close(); app.processEvents()
