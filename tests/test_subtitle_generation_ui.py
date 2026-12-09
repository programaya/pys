"""Prueba la generación de subtítulos desde la locución mediante un proceso simulado."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtWidgets import QApplication, QMessageBox
from app.store import Store
import app.ui.timeline_dialog as ui

class FakePlayer(QObject):
    errorOccurred = Signal(object, str)
    durationChanged = Signal(int)
    positionChanged = Signal(int)
    def __init__(self, parent): super().__init__(parent); self._source = QUrl()
    def setAudioOutput(self, value): pass
    def setVideoOutput(self, value): pass
    def setSource(self, value): self._source = value
    def source(self): return self._source
    def duration(self): return 3000
    def stop(self): pass
    def position(self): return 0
    def setPosition(self, value): pass

class FakeAudio:
    def __init__(self, parent): pass
    def setMuted(self, value): pass
    def setVolume(self, value): pass

class SubtitleGenerationTest(unittest.TestCase):
    def test_generate_uses_narration_timing_and_preserves_script(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'XDG_DATA_HOME': tmp, 'PYTHONPATH': tmp}), patch.object(ui, 'QMediaPlayer', FakePlayer), patch.object(ui, 'QAudioOutput', FakeAudio):
            root = Path(tmp); video = root/'video.mkv'; video.touch(); voice = root/'voice.wav'; voice.touch()
            (root/'faster_whisper.py').write_text('''from types import SimpleNamespace
class WhisperModel:
 def __init__(self,*a,**k): pass
 def transcribe(self,*a,**k):
  return iter([SimpleNamespace(start=0.5,end=1.5,text=" Hola ")]), SimpleNamespace(duration=3)
''')
            store = Store(root/'db'); ident = store.create('Video'); store.update(ident, source=str(video), script='Texto definitivo', metadata={'format':{'duration':'12'}}, narration={'path':str(voice)}, timeline={'offset':2})
            dialog = ui.TimelineDialog(store, ident); errors = []
            def choose_local(box):
                next(button for button in box.buttons() if button.text() == 'Solo modelo descargado').click(); return 0
            with patch.object(QMessageBox, 'exec', choose_local), patch.object(QMessageBox, 'warning', side_effect=lambda *args: errors.append(args[-1])):
                dialog.generate_subtitles(); timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if dialog.subtitle_process is None else None); timer.start()
                QTimer.singleShot(10000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(dialog.subtitle_process); self.assertEqual(errors, [])
            self.assertEqual(dialog.cues(), [{'start':'2.50','end':'3.50','text':'Hola'}]); self.assertEqual(store.get(ident)['script'], 'Texto definitivo')
            dialog.update_caption(3000); self.assertEqual(dialog.caption.text(), 'Hola')
            dialog.close(); store.db.close()
