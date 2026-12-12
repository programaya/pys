"""Comprueba la recuperación explícita de referencias sin modificar medios."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from app.store import Store
from app.ui.missing_media_dialog import MissingMediaDialog


class MissingMediaTest(unittest.TestCase):
    def test_relink_preserves_project_and_shared_profile(self):
        """Reubica video y logo preservando datos y configuración existentes."""
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); video = root / 'video.mkv'; video.write_bytes(b'original')
            logo = root / 'logo.png'; logo.write_bytes(b'logo')
            store = Store(root / 'db'); ident = store.create('Proyecto', 'App')
            store.save_profile(None, 'App', str(root / 'old-logo.png'), 'top_left', 25, 70)
            store.update(ident, source=str(root / 'old.mkv'), script='Conservar',
                         timeline={'start': 1}, presentation={'music_path': str(root / 'old.wav')})
            dialog = MissingMediaDialog(store, ident)
            self.assertEqual([item[0] for item in dialog.missing], ['source', 'music_path', 'logo'])
            dialog.items.setCurrentRow(0)
            with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(video), '')), patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.No):
                dialog.relink_selected()
            self.assertEqual(store.get(ident)['source'], str(root / 'old.mkv'))
            with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(video), '')), patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Yes):
                dialog.relink_selected()
            self.assertEqual(store.get(ident)['source'], str(video))
            self.assertEqual(store.get(ident)['script'], 'Conservar')
            self.assertEqual(json.loads(store.get(ident)['timeline']), {'start': 1})
            dialog.items.setCurrentRow(1)
            with patch.object(QFileDialog, 'getOpenFileName', return_value=(str(logo), '')), patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Yes) as question:
                dialog.relink_selected()
            self.assertIn('demás proyectos', question.call_args.args[2])
            self.assertEqual(store.profile_for('App')['logo'], str(logo))
            self.assertEqual(store.profile_for('App')['opacity'], 70)
            self.assertEqual(video.read_bytes(), b'original')
            dialog.close(); store.db.close(); app.processEvents()


if __name__ == '__main__':
    unittest.main()
