"""Editor Qt con subrayado y sugerencias ortográficas locales."""
from __future__ import annotations
import re
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QTextEdit
from app.services.spelling import SpellChecker

WORD = re.compile(r'[^\W\d_]+(?:[’\x27][^\W\d_]+)*', re.UNICODE)
MARKER = re.compile(r'\[(?:ESCENA|PAUSA):[^\]]*\]', re.IGNORECASE)


class SpellHighlighter(QSyntaxHighlighter):
    """Subraya palabras no reconocidas, sin cambiar el texto."""
    def __init__(self, document, checker: SpellChecker):
        super().__init__(document); self.checker = checker
        self.style = QTextCharFormat(); self.style.setUnderlineColor(QColor('#d92d20')); self.style.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)

    def highlightBlock(self, text: str) -> None:
        """Marca palabras del bloque; los offsets Qt se miden en UTF-16."""
        markers = [m.span() for m in MARKER.finditer(text)]
        for word in WORD.finditer(text):
            if any(start <= word.start() < end for start, end in markers): continue
            if not self.checker.check(word.group()):
                start = len(text[:word.start()].encode('utf-16-le')) // 2
                length = len(word.group().encode('utf-16-le')) // 2
                self.setFormat(start, length, self.style)


class SpellTextEdit(QTextEdit):
    """Agrega sugerencias al menú contextual sin autocorrección destructiva."""
    def __init__(self, parent=None):
        super().__init__(parent); self.checker = None; self.highlighter = None
        try:
            self.checker = SpellChecker(); self.highlighter = SpellHighlighter(self.document(), self.checker)
        except (OSError, RuntimeError): pass

    def contextMenuEvent(self, event):
        """Ofrece reemplazos para la palabra bajo el puntero y el menú habitual."""
        cursor = self.cursorForPosition(event.pos()); cursor.select(QTextCursor.SelectionType.WordUnderCursor); word = cursor.selectedText()
        menu = self.createStandardContextMenu()
        if self.checker and word and not self.checker.check(word):
            suggestions = self.checker.suggest(word)[:7]
            if suggestions:
                first = menu.actions()[0] if menu.actions() else None
                for replacement in suggestions:
                    action = QAction(replacement, menu)
                    menu.insertAction(first, action)
                    action.triggered.connect(lambda checked=False, text=replacement, c=QTextCursor(cursor): c.insertText(text))
                menu.insertSeparator(first)
        menu.exec(event.globalPos())
