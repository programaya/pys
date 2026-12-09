"""Regresión: el resultado de FFprobe se guarda desde el hilo gráfico."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication
import app.ui.window as ui


class FakePlayer(QObject):
    """Evita depender de un servidor de sonido para probar la importación."""
    durationChanged = Signal(int)
    positionChanged = Signal(int)
    errorOccurred = Signal(object, str)
    def setAudioOutput(self, value): pass
    def setVideoOutput(self, value): pass
    def stop(self): pass
    def setSource(self, value): pass
    def setPosition(self, value): pass


class FakeAudio:
    """Sustituye la salida de audio durante la prueba de persistencia."""
    def __init__(self, parent): pass
    def setVolume(self, value): pass


class ImportTest(unittest.TestCase):
    def test_import_saves_on_ui_thread(self):
        """Importa un MKV mediante el trabajador y verifica el registro guardado."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'XDG_DATA_HOME': tmp}), patch.object(ui, 'QMediaPlayer', FakePlayer), patch.object(ui, 'QAudioOutput', FakeAudio):
            window = ui.Window()
            ident = window.store.create('Prueba')
            window.refresh(ident)
            source = Path(tmp) / 'test.mkv'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=size=64x64:rate=10:duration=1', '-c:v', 'mpeg4', str(source)], check=True)
            errors = []
            window.error = errors.append
            window.import_path(str(source))
            timer = QTimer(); timer.setInterval(20)
            timer.timeout.connect(lambda: app.quit() if window.thread is None else None)
            timer.start()
            QTimer.singleShot(10000, app.quit)
            app.exec(); timer.stop()
            self.assertIsNone(window.thread, 'La importación no terminó')
            self.assertEqual(errors, [])
            row = window.store.list()[0]
            self.assertEqual(row['source'], str(source))
            self.assertEqual(row['status'], 'Video importado')
            self.assertEqual(window.row['id'], ident)
            window.close()


if __name__ == '__main__': unittest.main()
