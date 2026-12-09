"""Prueba del menú contextual y del reemplazo ortográfico en el editor Qt."""
import os
import unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QTimer
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QApplication, QMenu
from app.ui.spelling import SpellTextEdit


class SpellMenuTest(unittest.TestCase):
    def test_right_click_shows_and_applies_suggestion(self):
        """La sugerencia se muestra y reemplaza solamente la palabra elegida."""
        app = QApplication.instance() or QApplication([])
        edit = SpellTextEdit()
        if not edit.checker: self.skipTest('No hay diccionario es_AR disponible')
        edit.setPlainText('Otra holaa palabra')
        edit.resize(500, 120); edit.show(); app.processEvents()
        cursor = edit.textCursor(); cursor.setPosition(7)
        pos = edit.cursorRect(cursor).center()
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, edit.viewport().mapToGlobal(pos))
        shown = []
        def choose():
            menu = QApplication.activePopupWidget()
            if not isinstance(menu, QMenu):
                app.quit(); return
            shown.extend(action.text() for action in menu.actions())
            action = next((action for action in menu.actions() if action.text() == 'hola'), None)
            if action: action.trigger()
            menu.close()
        QTimer.singleShot(50, choose)
        edit.contextMenuEvent(event)
        self.assertIn('hola', shown)
        self.assertEqual(edit.toPlainText(), 'Otra hola palabra')
        edit.close()
