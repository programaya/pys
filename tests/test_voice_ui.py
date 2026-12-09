"""Prueba la importación asíncrona de locución con FFprobe y la interfaz Qt."""
import os
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox
from app.store import Store
import app.ui.voice_dialog as voice_ui


class FakePlayer(QObject):
    """Evita depender de un servidor de sonido durante la prueba."""
    errorOccurred = Signal(object, str)
    durationChanged = Signal(int)
    positionChanged = Signal(int)
    def setAudioOutput(self, value): pass
    def setSource(self, value): pass
    def setPosition(self, value): pass
    def stop(self): pass


class FakeAudio:
    def __init__(self, parent): pass
    def setVolume(self, value): pass


class VoiceUiTest(unittest.TestCase):
    def test_generate_full_with_simulated_provider(self):
        """Ejercita el proceso, progreso y guardado con un proveedor simulado."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'XDG_DATA_HOME': tmp, 'PYTHONPATH': tmp}), patch.object(voice_ui, 'QMediaPlayer', FakePlayer), patch.object(voice_ui, 'QAudioOutput', FakeAudio):
            module = Path(tmp) / 'edge_tts.py'
            module.write_text("import subprocess\nclass Communicate:\n def __init__(self,*a,**k): pass\n def save_sync(self,path): subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=0.2','-f','mp3','-y',path],check=True)\n")
            store = Store(Path(tmp) / 'db'); ident = store.create('Tutorial'); store.update(ident, script='Hola [PAUSA: 1 s] mundo')
            dialog = voice_ui.VoiceDialog(store, ident); output = Path(tmp) / 'voice.wav'; errors = []
            job = {'type': 'full', 'script': dialog.script, 'cache': str(Path(tmp) / 'cache'), 'output': str(output), 'voice': 'es-AR-ElenaNeural', 'rate': 0, 'pitch': 0, 'volume': 0, 'paragraph_pause': 0}
            with patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start_job(job)
                timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.process is None else None); timer.start()
                QTimer.singleShot(10000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(dialog.process); self.assertEqual(errors, [])
            self.assertTrue(output.is_file()); self.assertEqual(json.loads(store.get(ident)['narration'])['path'], str(output))
            dialog.close(); store.db.close()

    def test_import_external_audio(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'XDG_DATA_HOME': tmp}), patch.object(voice_ui, 'QMediaPlayer', FakePlayer), patch.object(voice_ui, 'QAudioOutput', FakeAudio):
            source = Path(tmp) / 'audio.wav'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=duration=0.2', str(source)], check=True)
            store = Store(Path(tmp) / 'db'); ident = store.create('Tutorial'); dialog = voice_ui.VoiceDialog(store, ident)
            errors = []
            with patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.start_job({'type': 'probe', 'path': str(source)})
                timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.process is None else None); timer.start()
                QTimer.singleShot(10000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(dialog.process, f'state={dialog.process.state() if dialog.process else None}, message={dialog.message.text()}, errors={errors}, result={dialog.result}, err={dialog.error}'); self.assertEqual(errors, [])
            self.assertIn(str(source), store.get(ident)['narration'])
            self.assertTrue(source.exists()); dialog.close(); store.db.close()
