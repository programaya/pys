"""Prueba de copia automática y recuperación a través de la ventana Qt."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
from app.services.recovery.backups import list_projects
import app.ui.window as ui


class FakePlayer(QObject):
    durationChanged = Signal(int)
    positionChanged = Signal(int)
    errorOccurred = Signal(object, str)
    def setAudioOutput(self, value): pass
    def setVideoOutput(self, value): pass
    def stop(self): pass
    def setSource(self, value): pass
    def setPosition(self, value): pass

class FakeAudio:
    def __init__(self, parent): pass
    def setVolume(self, value): pass

class RecoveryUiTest(unittest.TestCase):
    def test_daily_backup_and_recover(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'XDG_DATA_HOME': tmp}), patch.object(ui, 'QMediaPlayer', FakePlayer), patch.object(ui, 'QAudioOutput', FakeAudio):
            window = ui.Window(); ident = window.store.create('Tutorial'); window.store.update(ident, script='Libreto original')
            errors = []; window.error = errors.append
            window.daily_backup(); timer = QTimer(); timer.setInterval(20); timer.timeout.connect(lambda: app.quit() if window.thread is None else None); timer.start()
            QTimer.singleShot(10000, app.quit); app.exec(); timer.stop()
            self.assertIsNone(window.thread); self.assertEqual(errors, [])
            backups = list((Path(tmp) / 'programaya-studio' / 'backups').glob('*.sqlite3')); self.assertEqual(len(backups), 1)
            window.store.update(ident, script='Libreto editado')
            items = list_projects(backups[0])
            with patch.object(QInputDialog, 'getItem', return_value=('Tutorial (ID 1)', True)), patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Yes), patch.object(QMessageBox, 'information'):
                window.choose_recovery(items)
            self.assertEqual(len(window.store.list()), 2); self.assertEqual(window.store.get(ident)['script'], 'Libreto editado')
            self.assertEqual(window.row['script'], 'Libreto original')
            window.close()
