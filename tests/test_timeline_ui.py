"""Verifica persistencia del editor temporal sin dispositivos de audio reales."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtWidgets import QApplication
from app.store import Store
import app.ui.timeline_dialog as timeline_ui


class FakePlayer(QObject):
    errorOccurred = Signal(object, str)
    durationChanged = Signal(int)
    positionChanged = Signal(int)
    def __init__(self, parent): super().__init__(parent); self._source = QUrl(); self._position = 0
    def setAudioOutput(self, value): pass
    def setVideoOutput(self, value): pass
    def setSource(self, value): self._source = value
    def source(self): return self._source
    def duration(self): return 4000
    def stop(self): pass
    def position(self): return self._position
    def setPosition(self, value): self._position = value

class FakeAudio:
    def __init__(self, parent): pass
    def setMuted(self, value): pass
    def setVolume(self, value): pass

class TimelineUiTest(unittest.TestCase):
    def test_edit_and_reload(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            source = Path(tmp) / 'video.mkv'; source.touch()
            store = Store(Path(tmp) / 'db'); ident = store.create('Video'); store.update(ident, source=str(source), metadata={'format': {'duration': '12'}})
            dialog = timeline_ui.TimelineDialog(store, ident); dialog.start.setValue(1); dialog.end.setValue(10); dialog.offset.setValue(2); dialog.append_cue('2', '4', 'Hola'); dialog.append_cut('5', '6'); dialog.save(); dialog.close()
            reopened = timeline_ui.TimelineDialog(store, ident)
            self.assertEqual(reopened.start.value(), 1); self.assertEqual(reopened.offset.value(), 2); self.assertEqual(reopened.cues()[0]['text'], 'Hola'); self.assertEqual(reopened.cut_values(), [{'start': '5', 'end': '6'}])
            reopened.close(); store.db.close()

    def test_preview_markers_persist_and_follow_edits(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video'); store.update(ident, metadata={'format': {'duration': '12'}})
            dialog = timeline_ui.TimelineDialog(store, ident)
            dialog.player.setPosition(1000); dialog.mark_start()
            dialog.player.setPosition(11000); dialog.mark_end()
            dialog.player.setPosition(3000); dialog.mark_cut_start()
            dialog.player.setPosition(5000); dialog.mark_cut_end()
            self.assertEqual(dialog.cut_values(), [{'start': '3.00', 'end': '5.00'}])
            self.assertEqual(dialog.seek.markers, [(1000, 'start'), (11000, 'end'), (3000, 'cut'), (5000, 'cut')])
            dialog.cuts.item(0, 1).setText('6'); self.assertIn((6000, 'cut'), dialog.seek.markers)
            dialog.save(); dialog.close()
            reopened = timeline_ui.TimelineDialog(store, ident)
            self.assertEqual(reopened.seek.markers, [(1000, 'start'), (11000, 'end'), (3000, 'cut'), (6000, 'cut')])
            reopened.cuts.selectRow(0); reopened.remove_cut(); self.assertEqual(reopened.seek.markers, [(1000, 'start'), (11000, 'end')])
            reopened.close(); store.db.close()
