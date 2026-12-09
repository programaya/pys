"""Comprueba la navegación y persistencia entre las etapas del proyecto."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QDialog
import app.ui.window as ui
from test_import_ui import FakeAudio, FakePlayer


class VoicePage(QDialog):
    def __init__(self, store, project_id, parent=None):
        super().__init__(parent)
        self.script_seen = store.get(project_id)['script']


class WorkflowTabsTest(unittest.TestCase):
    def test_script_is_saved_before_opening_voice_and_project_switch(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'XDG_DATA_HOME': tmp}), patch.object(ui, 'QMediaPlayer', FakePlayer), patch.object(ui, 'QAudioOutput', FakeAudio), patch.object(ui, 'VoiceDialog', VoicePage):
            window = ui.Window()
            ident = window.store.create('Proyecto')
            window.refresh(ident)
            self.assertEqual(window.tabs.count(), 6)
            window.tabs.setCurrentIndex(2)
            window.active_page.script.setPlainText('Este es el libreto de prueba.')
            window.tabs.setCurrentIndex(3)
            self.assertEqual(window.active_page.script_seen, 'Este es el libreto de prueba.')
            other = window.store.create('Otro proyecto')
            window.refresh(other)
            self.assertEqual(window.tabs.currentIndex(), 0)
            self.assertEqual(window.row['id'], other)
            window.close()
            app.processEvents()


if __name__ == '__main__': unittest.main()
