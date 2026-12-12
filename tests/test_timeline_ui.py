"""Verifica persistencia del editor temporal sin dispositivos de audio reales."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject, QPoint, Signal, Qt, QUrl
from PySide6.QtTest import QTest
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
    def test_subtitle_review_warnings_and_seek(self):
        """La revisión señala problemas y busca el inicio sin alterar filas."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            store.update(ident, metadata={'format': {'duration': '12'}}, timeline={'cues': [
                {'start': 1, 'end': 1.5, 'text': 'a' * 43},
                {'start': 1.4, 'end': 3, 'text': 'Segunda línea'}]})
            dialog = timeline_ui.TimelineDialog(store, ident); dialog.table.setCurrentCell(0, 0)
            self.assertIn('menor a 1 s', dialog.subtitle_review.text())
            self.assertIn('42 caracteres', dialog.subtitle_review.text())
            self.assertIn('superior a 20 caracteres por segundo', dialog.subtitle_review.text())
            self.assertIn('superpone', dialog.subtitle_review.text())
            with patch.object(dialog, 'seek_to') as seek:
                dialog.seek_selected_cue(); seek.assert_called_once_with(1000)
            with patch.object(dialog, 'seek_to') as seek:
                dialog.navigate_cue(1); seek.assert_called_once_with(1400)
                self.assertEqual(dialog.table.currentRow(), 1)
                dialog.navigate_cue(1); self.assertEqual(seek.call_count, 1)
            dialog.table.setCurrentCell(0, 0)
            dialog.table.item(0, 0).setText('inválido'); dialog.update_subtitle_review()
            self.assertIn('tiempos válidos', dialog.subtitle_review.text())
            with patch.object(dialog, 'seek_to') as seek:
                dialog.seek_selected_cue(); seek.assert_not_called()
            dialog.close(); store.db.close()

    def test_visual_marks_are_saved_without_losing_other_timeline_data(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            store.update(ident, metadata={'format': {'duration': '12'}}, timeline={'future_option': 'conservar'})
            dialog = timeline_ui.TimelineDialog(store, ident); dialog.player.setPosition(3000)
            dialog.add_annotation('ellipse'); dialog.save(); dialog.close()
            reopened = timeline_ui.TimelineDialog(store, ident)
            self.assertEqual(reopened.annotation_values()[0]['kind'], 'ellipse')
            self.assertEqual(reopened.annotation_values()[0]['start'], '3.00')
            self.assertEqual(reopened.data['future_option'], 'conservar')
            reopened.close(); store.db.close()

    def test_timeline_ruler_uses_original_duration_and_handles_unknown(self):
        """La escala conserva marcas legibles sin inventar duración."""
        app = QApplication.instance() or QApplication([])
        ruler = timeline_ui.TimelineRuler(); ruler.resize(948, 27)
        ruler.duration = 60
        self.assertEqual(ruler.ticks(), [0, 10, 20, 30, 40, 50, 60])
        ruler.duration = 1
        self.assertEqual(len(ruler.ticks()), 11)
        ruler.duration = 0
        self.assertEqual(ruler.ticks(), [])
        ruler.close()

    def test_editor_help_is_available_on_controls(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            store.update(ident, metadata={'format': {'duration': '12'}})
            dialog = timeline_ui.TimelineDialog(store, ident)
            self.assertIn('Shift', dialog.overview.toolTip())
            self.assertIn('verde', dialog.seek.toolTip())
            self.assertIn('audio original silenciado', dialog.video.toolTip())
            self.assertIn('locución', dialog.cuts.toolTip())
            self.assertIn('video original', dialog.table.toolTip())
            dialog.close(); store.db.close()

    def test_track_overview_click_seeks_in_original_time(self):
        app = QApplication.instance() or QApplication([])
        overview = timeline_ui.TrackOverview(); overview.resize(298, 120); overview.duration = 12
        positions = []; overview.seek_requested.connect(positions.append)
        QTest.mouseClick(overview, Qt.MouseButton.LeftButton, pos=QPoint(190, 10))
        QTest.mouseClick(overview, Qt.MouseButton.LeftButton, pos=QPoint(290, 10))
        QTest.mouseClick(overview, Qt.MouseButton.LeftButton, pos=QPoint(20, 10))
        self.assertEqual(positions, [6000, 12000])
        overview.duration = 0
        QTest.mouseClick(overview, Qt.MouseButton.LeftButton, pos=QPoint(190, 10))
        self.assertEqual(positions, [6000, 12000])
        overview.close()

    def test_track_overview_follows_edits_and_ignores_incomplete_intervals(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            store.update(ident, metadata={'format': {'duration': '12'}}, narration={'path': 'voice.wav'}, presentation={'music_path': 'music.wav'})
            dialog = timeline_ui.TimelineDialog(store, ident)
            dialog.start.setValue(1); dialog.end.setValue(10); dialog.offset.setValue(2)
            dialog.append_cue('2', '4', 'Hola'); dialog.append_cut('5', ''); dialog.changed()
            tracks = {name: intervals for name, _, intervals in dialog.overview.tracks}
            self.assertEqual(tracks, {'Video': [(1, 10)], 'Locución': [(2, 6)], 'Música': [(1, 10)], 'Subtítulos': [(2, 4)], 'Cortes': []})
            dialog.cuts.item(0, 1).setText('6')
            self.assertEqual(dialog.overview.tracks[-1][2], [(5, 6)])
            dialog.close(); store.db.close()

    def test_track_selection_maps_visible_intervals_to_table_rows(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            store.update(ident, metadata={'format': {'duration': '12'}})
            dialog = timeline_ui.TimelineDialog(store, ident)
            dialog.append_cue('1', '', 'Incompleto'); dialog.append_cue('2', '4', 'Hola')
            dialog.append_cut('1', ''); dialog.append_cut('5', '6'); dialog.changed()
            dialog.overview.resize(298, 120)
            dialog.overview.select_at(140, 3 * 23 + 8)
            self.assertEqual(dialog.table.currentRow(), 1)
            dialog.overview.select_at(182, 4 * 23 + 8)
            self.assertEqual(dialog.cuts.currentRow(), 1)
            dialog.close(); store.db.close()

    def test_move_interval_validates_and_preserves_duration(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            store.update(ident, metadata={'format': {'duration': '12'}})
            dialog = timeline_ui.TimelineDialog(store, ident)
            dialog.append_cue('2', '4', 'Hola'); dialog.append_cue('7', '8', 'Otra')
            dialog.append_cut('4', '5'); dialog.changed()
            dialog.move_track_interval(3, 0, 1)
            self.assertEqual((dialog.cues()[0]['start'], dialog.cues()[0]['end']), ('3.00', '5.00'))
            dialog.move_track_interval(3, 0, 4)
            self.assertEqual((dialog.cues()[0]['start'], dialog.cues()[0]['end']), ('3.00', '5.00'))
            self.assertIn('No se modificó', dialog.state.text())
            dialog.move_track_interval(4, 0, 1)
            self.assertEqual(dialog.cut_values(), [{'start': '5.00', 'end': '6.00'}])
            dialog.move_track_interval(4, 0, 10)
            self.assertEqual(dialog.cut_values(), [{'start': '5.00', 'end': '6.00'}])
            dialog.save(); dialog.close()
            reopened = timeline_ui.TimelineDialog(store, ident)
            self.assertEqual(reopened.cut_values(), [{'start': '5.00', 'end': '6.00'}])
            reopened.close(); store.db.close()

    def test_shift_drag_emits_interval_move(self):
        app = QApplication.instance() or QApplication([])
        overview = timeline_ui.TrackOverview(); overview.resize(298, 120); overview.duration = 12
        overview.tracks = [('', '', [])] * 3 + [('Subtítulos', '', [(2, 4)]), ('Cortes', '', [])]
        moves = []; overview.interval_moved.connect(lambda *args: moves.append(args))
        QTest.mousePress(overview, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(140, 77))
        QTest.mouseRelease(overview, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(165, 77))
        self.assertEqual(moves, [(3, 0, 1.5)])
        overview.close()

    def test_shift_drag_resize_validates_and_persists(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.object(timeline_ui, 'QMediaPlayer', FakePlayer), patch.object(timeline_ui, 'QAudioOutput', FakeAudio):
            store = Store(Path(tmp) / 'db'); ident = store.create('Video')
            store.update(ident, metadata={'format': {'duration': '12'}})
            dialog = timeline_ui.TimelineDialog(store, ident)
            dialog.append_cue('2', '4', 'Hola'); dialog.append_cue('6', '8', 'Otra'); dialog.changed()
            dialog.overview.resize(298, 120)
            QTest.mousePress(dialog.overview, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(124, 77))
            QTest.mouseRelease(dialog.overview, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, QPoint(134, 77))
            self.assertEqual((dialog.cues()[0]['start'], dialog.cues()[0]['end']), ('2.60', '4.00'))
            dialog.resize_track_interval(3, 0, 'end', 3)
            self.assertEqual(dialog.cues()[0]['end'], '4.00')
            dialog.resize_track_interval(3, 0, 'end', 1)
            self.assertEqual(dialog.cues()[0]['end'], '5.00')
            dialog.append_cut('9', '10'); dialog.changed()
            dialog.resize_track_interval(4, 0, 'start', 2)
            self.assertEqual(dialog.cut_values(), [{'start': '9', 'end': '10'}])
            dialog.resize_track_interval(4, 0, 'end', 1)
            dialog.save(); dialog.close()
            reopened = timeline_ui.TimelineDialog(store, ident)
            self.assertEqual(reopened.cut_values(), [{'start': '9.00', 'end': '11.00'}])
            self.assertEqual(reopened.cues()[0]['end'], '5.00')
            reopened.close(); store.db.close()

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
