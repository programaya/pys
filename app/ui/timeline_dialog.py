"""Editor inicial de sincronización y subtítulos con vista previa local."""
from __future__ import annotations
import json
import math
import sys
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QMouseEvent, QPainter
from PySide6.QtWidgets import QStyle, QStyleOptionSlider
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QSlider, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from app.services.synchronization.timeline import export_subtitles, validate_clip
from app.services.tts.core import script_hash
from app.utils.workers import worker_command
from app.store import Store, project_dir


class MarkerSlider(QSlider):
    """Barra de posición con marcas de recorte e intervalos del original."""
    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.markers: list[tuple[int, str]] = []
        self.setMinimumHeight(28)

    def set_markers(self, markers: list[tuple[int, str]]) -> None:
        """Actualiza las marcas expresadas en milisegundos."""
        self.markers = markers
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        groove = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderGroove, self)
        handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self)
        span = max(0, groove.width() - handle.width())
        painter = QPainter(self)
        for value, kind in self.markers:
            if not self.minimum() <= value <= self.maximum():
                continue
            x = groove.x() + handle.width() // 2 + QStyle.sliderPositionFromValue(self.minimum(), self.maximum(), value, span, option.upsideDown)
            painter.setPen(QColor('#168345' if kind == 'start' else '#d13b35' if kind == 'end' else '#e49200'))
            painter.drawLine(x, 1, x, 8)
            painter.drawLine(x + 1, 1, x + 1, 8)
        painter.end()


class TimelineRuler(QWidget):
    """Escala de segundos alineada con las pistas del video original."""
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.duration = 0.0
        self.setFixedHeight(27)
        self.setToolTip('Escala en segundos del video original; las pistas usan esta misma referencia.')

    def ticks(self) -> list[float]:
        """Calcula marcas legibles sin superponer etiquetas en anchos pequeños."""
        if not math.isfinite(self.duration) or self.duration <= 0 or self.width() <= 98:
            return []
        target = self.duration / max(1, (self.width() - 98) // 85)
        magnitude = 10 ** math.floor(math.log10(target))
        fraction = target / magnitude
        step = next(value for value in (1, 2, 5, 10) if value >= fraction) * magnitude
        count = math.floor(self.duration / step + 1e-10)
        return [index * step for index in range(count + 1)]

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('#F1F5F9'))
        painter.setPen(QColor('#1E293B'))
        span = max(1, self.width() - 98)
        for value in self.ticks():
            x = 90 + round(span * value / self.duration)
            painter.drawLine(x, 20, x, 26)
            label = f'{value:g} s'
            label_x = min(x + 2, self.width() - painter.fontMetrics().horizontalAdvance(label))
            painter.drawText(label_x, 15, label)
        painter.end()


class TrackOverview(QWidget):
    """Representa pistas y permite desplazar la posición de reproducción."""
    seek_requested = Signal(int)
    interval_selected = Signal(int, int)
    interval_moved = Signal(int, int, float)
    interval_resized = Signal(int, int, str, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.duration = 0.0
        self.tracks: list[tuple[str, str, list[tuple[float, float]]]] = []
        self.position = 0.0
        self.drag_interval: tuple[int, int, float, str] | None = None
        self.setMinimumHeight(120)
        self.setToolTip('Las barras muestran dónde aparecen el video, la locución, la música y los subtítulos; la barra roja marca los intervalos a quitar. La línea vertical indica la posición actual. Los tiempos corresponden al video original. Hacé clic o arrastrá para mover la posición. Hacé clic en un subtítulo o corte para seleccionarlo; mantené Shift y arrastrá su centro para moverlo o uno de sus extremos para ajustar su duración. La música se representa durante el recorte.')

    def seek_at(self, x: float) -> None:
        """Convierte una posición horizontal en milisegundos del video."""
        left, right = 90, max(91, self.width() - 8)
        if self.duration > 0 and self.width() > 98:
            fraction = max(0.0, min(1.0, (x - left) / (right - left)))
            self.seek_requested.emit(round(fraction * self.duration * 1000))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().x() >= 90:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                hit = self.interval_at(event.position().x(), event.position().y())
                if hit is not None:
                    start, end = self.tracks[hit[0]][2][hit[1]]
                    span = self.width() - 98
                    start_x = 90 + span * start / self.duration
                    end_x = 90 + span * end / self.duration
                    x = event.position().x()
                    edge = min(6.0, max(1.0, (end_x - start_x) / 4))
                    mode = 'start' if abs(x - start_x) <= edge else 'end' if abs(x - end_x) <= edge else 'move'
                    self.drag_interval = (hit[0], hit[1], x, mode)
                    self.interval_selected.emit(*hit)
                event.accept()
                return
            self.select_at(event.position().x(), event.position().y())
            self.seek_at(event.position().x())
            event.accept()
        else:
            super().mousePressEvent(event)

    def select_at(self, x: float, y: float) -> None:
        """Selecciona un intervalo visible de subtítulos o cortes."""
        hit = self.interval_at(x, y)
        if hit is not None:
            self.interval_selected.emit(*hit)

    def interval_at(self, x: float, y: float) -> tuple[int, int] | None:
        """Devuelve la pista y el índice del primer intervalo bajo el cursor."""
        left, right = 90, max(91, self.width() - 8)
        index = int(y // 23)
        if self.duration <= 0 or self.width() <= 98 or not 0 <= index < len(self.tracks) or index not in (3, 4):
            return None
        if not 0 <= y - index * 23 - 3 < 17 or not left <= x <= right:
            return None
        time = (x - left) / (right - left) * self.duration
        for row, (start, end) in enumerate(self.tracks[index][2]):
            if start <= time < end:
                return index, row
        return None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag_interval is not None:
            event.accept()
        elif event.buttons() & Qt.MouseButton.LeftButton:
            self.seek_at(event.position().x())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.drag_interval is not None:
            track, row, start_x, mode = self.drag_interval
            self.drag_interval = None
            width = self.width() - 98
            if width > 0:
                delta = (event.position().x() - start_x) * self.duration / width
                if mode == 'move':
                    self.interval_moved.emit(track, row, delta)
                else:
                    self.interval_resized.emit(track, row, mode, delta)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('#F1F5F9'))
        left, right = 90, max(91, self.width() - 8)
        for index, (name, color, intervals) in enumerate(self.tracks):
            y = index * 23 + 3
            painter.setPen(QColor('#1E293B'))
            painter.drawText(2, y + 14, name)
            painter.fillRect(left, y, right - left, 17, QColor('#d8dce2'))
            if self.duration <= 0:
                continue
            for start, end in intervals:
                a = max(0.0, min(self.duration, start))
                b = max(0.0, min(self.duration, end))
                if b > a:
                    x = left + round((right - left) * a / self.duration)
                    width = max(1, round((right - left) * b / self.duration) - (x - left))
                    painter.fillRect(x, y, width, 17, QColor(color))
        if self.duration > 0:
            x = left + round((right - left) * max(0, min(self.duration, self.position)) / self.duration)
            painter.setPen(QColor('#222222'))
            painter.drawLine(x, 0, x, len(self.tracks) * 23)
        painter.end()


class TimelineDialog(QDialog):
    """Guarda recorte, posición de locución y subtítulos sin tocar los originales."""
    def __init__(self, store: Store, project_id: int, parent=None):
        super().__init__(parent); self.store = store; self.project_id = project_id; self.loading = True; self.subtitle_process = None; self.subtitle_buffer = b''; self.subtitle_result = None; self.subtitle_error = None; self.subtitle_cancelled = False
        self.setWindowTitle('Edición y sincronización'); self.resize(1050, 750)
        row = store.get(project_id); self.source = row['source']; self.narration = json.loads(row['narration']); self.data = json.loads(row['timeline']); metadata = json.loads(row['metadata']); self.presentation = json.loads(row['presentation'])
        try: self.duration = float(metadata.get('format', {}).get('duration', 0))
        except (TypeError, ValueError): self.duration = 0
        self.duration = max(0, self.duration)
        layout = QVBoxLayout(self)
        warning = QLabel()
        narration_path = self.narration.get('path', '')
        if not narration_path or not Path(narration_path).is_file(): warning.setText('No hay locución accesible; podés ajustar el video y los subtítulos manualmente.')
        elif self.narration.get('script_hash') and self.narration['script_hash'] != script_hash(row['script']): warning.setText('El libreto cambió desde que se generó la locución. Revisá la sincronización.')
        layout.addWidget(warning)
        editor = QSplitter(Qt.Orientation.Vertical); layout.addWidget(editor, 1)
        preview = QWidget(); preview_layout = QVBoxLayout(preview); editor.addWidget(preview)
        self.video = QVideoWidget(); self.video.setMinimumHeight(220); self.video.setToolTip('Vista previa con el audio original silenciado. Verificá la locución y los subtítulos antes de exportar.'); preview_layout.addWidget(self.video, 1)
        self.caption = QLabel('Subtítulo en este momento: ninguno'); self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter); self.caption.setWordWrap(True); self.caption.setStyleSheet('QLabel { background: #E2E8F0; color: #1E293B; padding: 6px; }'); self.caption.setToolTip('Muestra el subtítulo activo en la posición actual del video.'); preview_layout.addWidget(self.caption)
        self.player = QMediaPlayer(self); self.original_audio = QAudioOutput(self); self.original_audio.setMuted(True); self.player.setAudioOutput(self.original_audio); self.player.setVideoOutput(self.video)
        self.voice = QMediaPlayer(self); self.voice_audio = QAudioOutput(self); self.voice_audio.setVolume(.8); self.voice.setAudioOutput(self.voice_audio)
        self.player.errorOccurred.connect(lambda code, msg: QMessageBox.warning(self, 'Video', msg) if msg else None); self.voice.errorOccurred.connect(lambda code, msg: QMessageBox.warning(self, 'Locución', msg) if msg else None)
        if self.source and Path(self.source).is_file(): self.player.setSource(QUrl.fromLocalFile(self.source))
        if narration_path and Path(narration_path).is_file(): self.voice.setSource(QUrl.fromLocalFile(narration_path))
        transport = QHBoxLayout(); preview_layout.addLayout(transport)
        play = QPushButton('Reproducir / pausar'); play.clicked.connect(self.toggle); transport.addWidget(play)
        self.seek = MarkerSlider(); self.seek.setRange(0, int(self.duration * 1000)); self.seek.setToolTip('Mové el cursor para cambiar la posición. Marcas: verde = inicio del recorte; rojo = fin; naranja = intervalos a quitar.'); self.seek.sliderMoved.connect(self.seek_to); transport.addWidget(self.seek, 1)
        self.clock = QLabel('0,00 s'); transport.addWidget(self.clock)
        self.ruler = TimelineRuler(); preview_layout.addWidget(self.ruler)
        self.overview = TrackOverview(); self.overview.seek_requested.connect(self.seek_to); self.overview.interval_selected.connect(self.select_track_interval); self.overview.interval_moved.connect(self.move_track_interval); self.overview.interval_resized.connect(self.resize_track_interval); preview_layout.addWidget(self.overview)
        marks = QHBoxLayout(); preview_layout.addLayout(marks)
        for index, (title, action) in enumerate([('Fijar inicio aquí', self.mark_start), ('Fijar fin aquí', self.mark_end), ('Inicio de corte aquí', self.mark_cut_start), ('Fin de corte aquí', self.mark_cut_end)]):
            if index == 2:
                marks = QHBoxLayout(); preview_layout.addLayout(marks)
            button = QPushButton(title); button.clicked.connect(action); marks.addWidget(button)
        properties = QTabWidget(); editor.addWidget(properties); editor.setSizes([420, 250])
        timing_page = QWidget(); fields = QFormLayout(timing_page); properties.addTab(timing_page, 'Sincronización')
        self.start = self.make_time(self.data.get('start', 0)); self.end = self.make_time(self.data.get('end', self.duration)); self.offset = self.make_time(self.data.get('offset', 0))
        fields.addRow('Inicio del recorte (s):', self.start); fields.addRow('Fin del recorte (s):', self.end); fields.addRow('Inicio de la locución en el video (s):', self.offset)
        self.comparison = QLabel(); self.comparison.setWordWrap(True); fields.addRow('Comparación:', self.comparison); self.voice.durationChanged.connect(self.update_comparison); self.voice.durationChanged.connect(self.update_tracks)
        cuts_page = QWidget(); cuts_layout = QVBoxLayout(cuts_page); properties.addTab(cuts_page, 'Cortes')
        cuts_layout.addWidget(QLabel('Intervalos para quitar:'))
        self.cuts = QTableWidget(0, 2); self.cuts.setToolTip('Los tiempos corresponden al video original. Los cortes no deben atravesar la locución ni los subtítulos incluidos.'); self.cuts.setHorizontalHeaderLabels(['Inicio (s)', 'Fin (s)']); self.cuts.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.cuts.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); cuts_layout.addWidget(self.cuts)
        for cut in self.data.get('cuts', []): self.append_cut(str(cut.get('start', '')), str(cut.get('end', '')))
        cut_buttons = QHBoxLayout(); cuts_layout.addLayout(cut_buttons)
        for title, fn in [('Marcar intervalo a quitar', self.add_cut), ('Quitar marca de corte', self.remove_cut)]:
            button = QPushButton(title); button.clicked.connect(fn); cut_buttons.addWidget(button)
        subtitles_page = QWidget(); subtitles_layout = QVBoxLayout(subtitles_page); properties.addTab(subtitles_page, 'Subtítulos')
        subtitles_layout.addWidget(QLabel('Subtítulos:'))
        self.table = QTableWidget(0, 3); self.table.setToolTip('Los tiempos corresponden al video original. Revisá el texto y su sincronización con la locución.'); self.table.setHorizontalHeaderLabels(['Inicio (s)', 'Fin (s)', 'Texto']); self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch); self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); subtitles_layout.addWidget(self.table, 1)
        for cue in self.data.get('cues', []): self.append_cue(str(cue.get('start', '')), str(cue.get('end', '')), str(cue.get('text', '')))
        review_controls = QHBoxLayout(); subtitles_layout.addLayout(review_controls)
        for label, delta in (('Anterior', -1), ('Siguiente', 1)):
            button = QPushButton(label); button.clicked.connect(lambda checked=False, step=delta: self.navigate_cue(step)); review_controls.addWidget(button)
        review_button = QPushButton('Ir al subtítulo seleccionado'); review_button.clicked.connect(self.seek_selected_cue); review_controls.addWidget(review_button)
        self.subtitle_review = QLabel(); self.subtitle_review.setWordWrap(True); subtitles_layout.addWidget(self.subtitle_review)
        self.table.currentCellChanged.connect(self.update_subtitle_review)
        auto = QHBoxLayout(); subtitles_layout.addLayout(auto)
        self.subtitle_model = QComboBox()
        for name, size in [('tiny', '≈ 80 MB'), ('base', '≈ 150 MB'), ('small', '≈ 500 MB'), ('medium', '≈ 1,5 GB')]: self.subtitle_model.addItem(f'{name} ({size})', name)
        auto.addWidget(QLabel('Modelo local:')); auto.addWidget(self.subtitle_model)
        self.generate_btn = QPushButton('Generar desde locución'); self.generate_btn.clicked.connect(self.generate_subtitles); auto.addWidget(self.generate_btn)
        self.cancel_subtitles_btn = QPushButton('Cancelar generación'); self.cancel_subtitles_btn.setEnabled(False); self.cancel_subtitles_btn.clicked.connect(self.cancel_subtitles); auto.addWidget(self.cancel_subtitles_btn)
        buttons = QHBoxLayout(); subtitles_layout.addLayout(buttons); self.cue_buttons = []
        for index, (text, action) in enumerate([('Agregar subtítulo', self.add_cue), ('Quitar subtítulo', self.remove_cue), ('Exportar SRT', lambda: self.export(False)), ('Exportar VTT', lambda: self.export(True))]):
            if index == 2:
                buttons = QHBoxLayout(); subtitles_layout.addLayout(buttons)
            button = QPushButton(text); button.clicked.connect(action); buttons.addWidget(button); self.cue_buttons.append(button)
        marks_page = QWidget(); marks_layout = QVBoxLayout(marks_page); properties.addTab(marks_page, 'Marcas visuales')
        marks_help = QLabel('Las marcas y el puntero se agregan al video exportado. Editá forma, color, tiempos y posición en la tabla.'); marks_help.setWordWrap(True); marks_layout.addWidget(marks_help)
        marks_help.setToolTip('Formas: rectángulo, círculo o puntero. Colores: rojo, amarillo, verde, azul o blanco. X, Y, ancho y alto son porcentajes del video original. Los tiempos están en segundos del original. El puntero nuevo no reemplaza al grabado.')
        self.annotations = QTableWidget(0, 8); self.annotations.setHorizontalHeaderLabels(['Forma', 'Color', 'Inicio (s)', 'Fin (s)', 'X %', 'Y %', 'Ancho %', 'Alto %']); self.annotations.setToolTip(marks_help.toolTip()); self.annotations.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents); self.annotations.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); marks_layout.addWidget(self.annotations)
        for item in self.data.get('annotations', []): self.append_annotation(item)
        mark_actions = QHBoxLayout(); marks_layout.addLayout(mark_actions)
        for title, fn in [('Agregar rectángulo', lambda: self.add_annotation('rectangle')), ('Agregar círculo', lambda: self.add_annotation('ellipse')), ('Agregar puntero', lambda: self.add_annotation('pointer')), ('Quitar marca', self.remove_annotation)]:
            button = QPushButton(title); button.clicked.connect(fn); mark_actions.addWidget(button)
        self.properties = properties
        self.player.positionChanged.connect(self.position_changed)
        self.state = QLabel(''); layout.addWidget(self.state)
        self.save_timer = QTimer(self); self.save_timer.setSingleShot(True); self.save_timer.setInterval(400); self.save_timer.timeout.connect(self.save)
        for control in (self.start, self.end, self.offset): control.valueChanged.connect(self.changed)
        self.table.itemChanged.connect(self.changed); self.cuts.itemChanged.connect(self.changed); self.annotations.itemChanged.connect(self.changed); self.loading = False; self.update_comparison(); self.update_markers(); self.update_tracks(); self.update_subtitle_review()
        self.sync_timer = QTimer(self); self.sync_timer.setInterval(100); self.sync_timer.timeout.connect(self.sync_audio); self.sync_timer.start()

    def make_time(self, value):
        """Construye un control de segundos limitado a la duración del video."""
        box = QDoubleSpinBox(); box.setRange(0, self.duration); box.setDecimals(2); box.setSingleStep(.1); box.setValue(float(value)); box.setSuffix(' s'); return box
    def append_cue(self, start, end, text):
        row = self.table.rowCount(); self.table.insertRow(row)
        for col, value in enumerate((start, end, text)): self.table.setItem(row, col, QTableWidgetItem(value))
    def append_cut(self, start, end):
        row = self.cuts.rowCount(); self.cuts.insertRow(row)
        for col, value in enumerate((start, end)): self.cuts.setItem(row, col, QTableWidgetItem(value))
    def append_annotation(self, item: dict) -> None:
        """Agrega una marca editable sin modificar sus tiempos guardados."""
        row = self.annotations.rowCount(); self.annotations.insertRow(row)
        translations = {'rectangle': 'rectángulo', 'ellipse': 'círculo', 'pointer': 'puntero', 'red': 'rojo', 'yellow': 'amarillo', 'green': 'verde', 'blue': 'azul', 'white': 'blanco'}
        for col, key in enumerate(('kind', 'color', 'start', 'end', 'x', 'y', 'width', 'height')):
            value = str(item.get(key, '')); self.annotations.setItem(row, col, QTableWidgetItem(translations.get(value, value)))

    def annotation_values(self) -> list[dict[str, str]]:
        """Conserva también campos incompletos para permitir corregirlos."""
        keys = ('kind', 'color', 'start', 'end', 'x', 'y', 'width', 'height')
        translations = {'rectángulo': 'rectangle', 'círculo': 'ellipse', 'puntero': 'pointer', 'rojo': 'red', 'amarillo': 'yellow', 'verde': 'green', 'azul': 'blue', 'blanco': 'white'}
        result = []
        for row in range(self.annotations.rowCount()):
            item = {key: self.annotations.item(row, col).text().strip() if self.annotations.item(row, col) else '' for col, key in enumerate(keys)}
            for key in ('kind', 'color'): item[key] = translations.get(item[key].casefold(), item[key])
            result.append(item)
        return result

    def add_annotation(self, kind: str) -> None:
        """Crea una marca inicial editable en la posición actual."""
        start = min(self.player.position() / 1000, max(0, self.duration - .1))
        self.append_annotation({'kind': kind, 'color': 'white' if kind == 'pointer' else 'red', 'start': f'{start:.2f}', 'end': f'{min(self.duration, start + 2):.2f}', 'x': 25, 'y': 25, 'width': 8 if kind == 'pointer' else 50, 'height': 12 if kind == 'pointer' else 50})
        self.changed()

    def remove_annotation(self) -> None:
        """Quita únicamente la marca seleccionada."""
        row = self.annotations.currentRow()
        if row >= 0: self.annotations.removeRow(row); self.changed()
    def cut_values(self):
        """Conserva texto incompleto para permitir continuar la edición."""
        return [{key: self.cuts.item(i, col).text() if self.cuts.item(i, col) else '' for col, key in enumerate(('start', 'end'))} for i in range(self.cuts.rowCount())]
    def mark_start(self) -> None:
        """Fija el inicio del recorte en la posición de la vista previa."""
        self.start.setValue(self.player.position() / 1000)

    def mark_end(self) -> None:
        """Fija el fin del recorte en la posición de la vista previa."""
        self.end.setValue(self.player.position() / 1000)

    def mark_cut_start(self) -> None:
        """Agrega un intervalo con inicio en la posición actual."""
        self.add_cut()
        self.cuts.selectRow(self.cuts.rowCount() - 1)

    def mark_cut_end(self) -> None:
        """Completa el intervalo seleccionado con la posición actual."""
        row = self.cuts.currentRow()
        if row < 0:
            self.state.setText('Seleccioná un intervalo o marcá primero su inicio.')
            return
        self.cuts.setItem(row, 1, QTableWidgetItem(f'{self.player.position()/1000:.2f}'))
        self.changed()

    def update_markers(self) -> None:
        """Refleja en la barra los valores válidos, incluso intervalos incompletos."""
        markers = [(round(self.start.value() * 1000), 'start'), (round(self.end.value() * 1000), 'end')]
        for cut in self.cut_values():
            for value in cut.values():
                try:
                    number = float(value)
                    if 0 <= number <= self.duration:
                        markers.append((round(number * 1000), 'cut'))
                except (ValueError, TypeError, OverflowError):
                    pass
        self.seek.set_markers(markers)

    def add_cut(self): self.append_cut(f'{self.player.position()/1000:.2f}', ''); self.changed()
    def remove_cut(self):
        index = self.cuts.currentRow()
        if index >= 0: self.cuts.removeRow(index); self.changed()
    def cues(self):
        """Devuelve campos como cadenas para preservar ediciones incompletas."""
        return [{key: self.table.item(i, col).text() if self.table.item(i, col) else '' for col, key in enumerate(('start', 'end', 'text'))} for i in range(self.table.rowCount())]
    def changed(self, *args):
        if not self.loading: self.save_timer.start(); self.update_comparison(); self.update_caption(self.player.position()); self.update_markers(); self.update_tracks(); self.update_subtitle_review()

    def update_subtitle_review(self, *_args: object) -> None:
        """Informa errores temporales y observaciones orientativas de la fila seleccionada."""
        row = self.table.currentRow()
        if row < 0:
            self.subtitle_review.setText('Seleccioná un subtítulo para revisar sus tiempos y texto.')
            return
        cues = self.cues()
        cue = cues[row]
        try:
            start, end = float(cue['start']), float(cue['end'])
            if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start or end > self.duration or not cue['text'].strip():
                raise ValueError
        except (ValueError, TypeError):
            self.subtitle_review.setText('Completá el texto y tiempos válidos dentro del video.')
            return
        notes = []
        length = end - start
        if length < 1: notes.append('duración menor a 1 s')
        if length > 7: notes.append('duración mayor a 7 s')
        speed = len(cue['text'].replace('\n', '')) / length
        if speed > 20: notes.append('lectura superior a 20 caracteres por segundo')
        if any(len(line) > 42 for line in cue['text'].splitlines()): notes.append('alguna línea supera 42 caracteres')
        if row and self._cue_overlap(cues[row - 1], start, end): notes.append('se superpone con el subtítulo anterior')
        if row + 1 < len(cues) and self._cue_overlap(cues[row + 1], start, end): notes.append('se superpone con el subtítulo siguiente')
        self.subtitle_review.setText(f'Duración: {length:.2f} s · lectura: {speed:.1f} caracteres/s. ' + ('Revisá: ' + '; '.join(notes) + '. Los límites de duración, velocidad y texto son orientativos.' if notes else 'Sin observaciones orientativas; revisá la sincronización con la locución.'))

    @staticmethod
    def _cue_overlap(other: dict[str, str], start: float, end: float) -> bool:
        """Comprueba solapamiento solo cuando la fila vecina tiene tiempos válidos."""
        try:
            a, b = float(other['start']), float(other['end'])
            return math.isfinite(a) and math.isfinite(b) and a < b and a < end and b > start
        except (ValueError, TypeError, KeyError):
            return False

    def navigate_cue(self, step: int) -> None:
        """Selecciona el subtítulo vecino y sitúa la vista previa en su inicio."""
        count = self.table.rowCount()
        if not count:
            self.subtitle_review.setText('No hay subtítulos para revisar.')
            return
        current = self.table.currentRow()
        target = (0 if step > 0 else count - 1) if current < 0 else current + step
        if not 0 <= target < count:
            self.subtitle_review.setText('Ya estás en el primer subtítulo.' if step < 0 else 'Ya estás en el último subtítulo.')
            return
        self.table.setCurrentCell(target, 0)
        self.seek_selected_cue()

    def seek_selected_cue(self) -> None:
        """Sitúa la vista previa al comienzo del subtítulo seleccionado."""
        row = self.table.currentRow()
        if row < 0:
            self.subtitle_review.setText('Seleccioná primero un subtítulo.')
            return
        try:
            start = float(self.cues()[row]['start'])
            if not math.isfinite(start) or not 0 <= start <= self.duration:
                raise ValueError
        except (ValueError, TypeError):
            self.subtitle_review.setText('Indicá un inicio válido dentro del video.')
            return
        self.seek_to(round(start * 1000))
        self.subtitle_review.setText('Posición ubicada. Usá Reproducir / pausar para escuchar y revisar la locución.')

    def update_tracks(self, *args: object) -> None:
        """Actualiza el resumen sin interpretar campos temporales incompletos."""
        if self.loading:
            return
        self.track_rows: dict[int, list[int]] = {3: [], 4: []}
        def intervals(rows: list[dict[str, str]], track: int) -> list[tuple[float, float]]:
            result = []
            for index, row in enumerate(rows):
                try:
                    start, end = float(row['start']), float(row['end'])
                    if 0 <= start < end <= self.duration:
                        result.append((start, end))
                        self.track_rows[track].append(index)
                except (ValueError, TypeError, KeyError):
                    continue
            return result
        clip = [(self.start.value(), self.end.value())]
        voice_duration = self.voice.duration() / 1000
        voice = [(self.offset.value(), self.offset.value() + voice_duration)] if self.narration.get('path') and voice_duration > 0 else []
        music = clip if self.presentation.get('music_path') else []
        self.overview.duration = self.duration
        self.ruler.duration = self.duration; self.ruler.update()
        self.overview.tracks = [('Video', '#3777b9', clip), ('Locución', '#5b9b68', voice), ('Música', '#9a68b4', music), ('Subtítulos', '#c69832', intervals(self.cues(), 3)), ('Cortes', '#d65b4b', intervals(self.cut_values(), 4))]
        self.overview.update()

    def select_track_interval(self, track: int, interval: int) -> None:
        """Selecciona la fila original aun si hay intervalos incompletos."""
        rows = self.track_rows.get(track, [])
        if 0 <= interval < len(rows):
            table = self.table if track == 3 else self.cuts
            self.properties.setCurrentIndex(2 if track == 3 else 1)
            table.selectRow(rows[interval])
            table.scrollToItem(table.item(rows[interval], 0))

    def move_track_interval(self, track: int, interval: int, delta: float) -> None:
        """Desplaza un intervalo completo solo si el resultado es válido."""
        self.change_track_interval(track, interval, 'move', delta)

    def resize_track_interval(self, track: int, interval: int, edge: str, delta: float) -> None:
        """Ajusta un extremo del intervalo solo si el resultado es válido."""
        if edge in ('start', 'end'):
            self.change_track_interval(track, interval, edge, delta)

    def change_track_interval(self, track: int, interval: int, mode: str, delta: float) -> None:
        """Valida una modificación temporal antes de aplicar ambas celdas."""
        from app.services.synchronization.timeline import validate_cues, validate_cuts
        rows = self.track_rows.get(track, [])
        if not 0 <= interval < len(rows) or abs(delta) < 0.005:
            return
        row = rows[interval]
        values = self.cues() if track == 3 else self.cut_values()
        try:
            start = round(float(values[row]['start']) + (delta if mode in ('move', 'start') else 0), 2)
            end = round(float(values[row]['end']) + (delta if mode in ('move', 'end') else 0), 2)
            values[row]['start'], values[row]['end'] = f'{start:.2f}', f'{end:.2f}'
            if track == 3:
                validate_cues(values, self.duration)
            else:
                cuts = validate_cuts(values, self.start.value(), self.end.value())
                voice_duration = self.voice.duration() / 1000
                if self.narration.get('path') and voice_duration and any(a < self.offset.value() + voice_duration and b > self.offset.value() for a, b in cuts):
                    raise ValueError('Un corte atraviesa la locución.')
        except (ValueError, TypeError, KeyError) as exc:
            self.state.setText(f'No se modificó el intervalo: {exc}')
            return
        table = self.table if track == 3 else self.cuts
        table.blockSignals(True)
        try:
            table.item(row, 0).setText(values[row]['start'])
            table.item(row, 1).setText(values[row]['end'])
        finally:
            table.blockSignals(False)
        self.changed()
        self.state.setText('Intervalo actualizado; revisá la sincronización.')
    def save(self):
        """Persiste valores editados, incluso subtítulos incompletos."""
        try:
            self.store.update(self.project_id, timeline={**self.data, 'start': self.start.value(), 'end': self.end.value(), 'offset': self.offset.value(), 'cues': self.cues(), 'cuts': self.cut_values(), 'annotations': self.annotation_values()}); self.state.setText('Cambios guardados.')
        except Exception as exc: self.state.setText('No se pudieron guardar los cambios.'); QMessageBox.warning(self, 'Error al guardar', str(exc))
    def update_comparison(self, *args):
        voice_duration = self.voice.duration() / 1000
        available = max(0, self.end.value() - max(self.start.value(), self.offset.value()))
        try:
            from app.services.synchronization.timeline import validate_cuts
            cuts = validate_cuts(self.cut_values(), self.start.value(), self.end.value())
            available -= sum(max(0, b - max(a, self.offset.value(), self.start.value())) for a, b in cuts)
            available = max(0, available)
        except ValueError: pass
        lost = max(0, self.start.value() - self.offset.value())
        if not voice_duration: self.comparison.setText('La duración de la locución aún no está disponible.'); return
        delta = available - max(0, voice_duration - lost)
        message = f'Locución: {voice_duration:.2f} s · video disponible: {available:.2f} s · ' + (f'sobran {delta:.2f} s.' if delta >= 0 else f'faltan {-delta:.2f} s; la vista previa cortaría el audio al final del recorte.')
        if lost: message += f' El inicio del recorte omite {min(lost, voice_duration):.2f} s de locución.'
        self.comparison.setText(message)
    def add_cue(self): self.append_cue(f'{self.player.position()/1000:.2f}', '', ''); self.changed()
    def remove_cue(self):
        index = self.table.currentRow()
        if index >= 0: self.table.removeRow(index); self.changed()
    def generate_subtitles(self):
        """Transcribe la locución localmente y requiere revisión del resultado."""
        if self.subtitle_process: return
        path = self.narration.get('path', '')
        if not path or not Path(path).is_file(): QMessageBox.warning(self, 'Subtítulos', 'Asociá primero una locución accesible.'); return
        if self.table.rowCount() and QMessageBox.question(self, 'Reemplazar subtítulos', '¿Reemplazar los subtítulos actuales si la generación termina correctamente?') != QMessageBox.StandardButton.Yes: return
        choice = QMessageBox(self); choice.setWindowTitle('Modelo de transcripción'); choice.setText(f"Modelo {self.subtitle_model.currentText()}. La locución se transcribe localmente. Si el modelo no está en caché, ¿permitís descargarlo? Después deberás revisar texto y tiempos.")
        download = choice.addButton('Permitir descarga', QMessageBox.ButtonRole.YesRole); local = choice.addButton('Solo modelo descargado', QMessageBox.ButtonRole.NoRole); choice.addButton('Cancelar', QMessageBox.ButtonRole.RejectRole); choice.exec()
        if choice.clickedButton() not in (download, local): return
        self.subtitle_offset = self.offset.value(); self.subtitle_buffer = b''; self.subtitle_result = None; self.subtitle_error = None; self.subtitle_cancelled = False
        self.table.setEnabled(False); self.offset.setEnabled(False); self.generate_btn.setEnabled(False); self.subtitle_model.setEnabled(False); self.cancel_subtitles_btn.setEnabled(True)
        for button in self.cue_buttons: button.setEnabled(False)
        self.state.setText('Preparando la transcripción local de la locución…')
        self.subtitle_process = QProcess(self); self.subtitle_process.setWorkingDirectory(str(Path(__file__).resolve().parents[2])); self.subtitle_process.readyReadStandardOutput.connect(self.subtitle_output); self.subtitle_process.readyReadStandardError.connect(self.subtitle_stderr); self.subtitle_process.errorOccurred.connect(self.subtitle_process_error); self.subtitle_process.finished.connect(self.subtitle_finished)
        mode = 'download' if choice.clickedButton() == download else 'local'
        program, args = worker_command('transcription', path, self.subtitle_model.currentData(), mode); self.subtitle_process.start(program, args)

    @Slot()
    def subtitle_output(self):
        """Recibe progreso y segmentos sin asignar tiempos de la voz original."""
        self.subtitle_buffer += bytes(self.subtitle_process.readAllStandardOutput()); prefix = b'PROGRAMAYA_EVENT:'
        while b'\n' in self.subtitle_buffer:
            line, self.subtitle_buffer = self.subtitle_buffer.split(b'\n', 1)
            if not line.startswith(prefix): continue
            try:
                event = json.loads(line[len(prefix):]); kind, value = event['type'], event['value']
                if kind == 'stage': self.state.setText(value)
                elif kind == 'progress': self.state.setText(f'Transcripción de la locución: {value:.0f} %')
                elif kind == 'result': self.subtitle_result = value
                elif kind == 'error': self.subtitle_error = value
            except (ValueError, KeyError, TypeError): self.subtitle_error = 'Respuesta de transcripción inválida.'
    @Slot()
    def subtitle_stderr(self): self.subtitle_process.readAllStandardError()
    @Slot(QProcess.ProcessError)
    def subtitle_process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart: self.subtitle_error = 'No se pudo iniciar la transcripción.'; self.subtitle_finished(-1, QProcess.ExitStatus.CrashExit)
    @Slot(int, QProcess.ExitStatus)
    def subtitle_finished(self, code, status):
        if not self.subtitle_process: return
        self.subtitle_output(); self.subtitle_stderr()
        if self.subtitle_cancelled: self.state.setText('Generación cancelada; se conservaron los subtítulos anteriores.')
        elif code == 0 and self.subtitle_result is not None:
            try:
                cues = [{'start': float(segment['start']) + self.subtitle_offset, 'end': float(segment['end']) + self.subtitle_offset, 'text': str(segment['text']).strip()} for segment in self.subtitle_result if str(segment['text']).strip()]
                if not cues: raise ValueError('No se detectó voz en la locución; se conservaron los subtítulos anteriores.')
                from app.services.synchronization.timeline import validate_cues
                validate_cues(cues, self.duration)
                self.table.setRowCount(0)
                for cue in cues: self.append_cue(f"{cue['start']:.2f}", f"{cue['end']:.2f}", cue['text'])
                self.changed(); self.state.setText('Subtítulos generados a partir de la locución. Revisá y corregí el texto y los tiempos.')
            except (ValueError, TypeError, KeyError) as exc: QMessageBox.warning(self, 'No se aplicaron subtítulos', str(exc)); self.state.setText('Se conservaron los subtítulos anteriores. Verificá la posición de la locución.')
        else: QMessageBox.warning(self, 'Error de transcripción', self.subtitle_error or 'No se pudo transcribir la locución.'); self.state.setText('No se modificaron los subtítulos.')
        self.subtitle_process.deleteLater(); self.subtitle_process = None; self.table.setEnabled(True); self.offset.setEnabled(True); self.generate_btn.setEnabled(True); self.subtitle_model.setEnabled(True); self.cancel_subtitles_btn.setEnabled(False)
        for button in self.cue_buttons: button.setEnabled(True)
    def cancel_subtitles(self):
        if self.subtitle_process: self.subtitle_cancelled = True; self.state.setText('Cancelando…'); self.subtitle_process.kill()
    def update_caption(self, value):
        """Muestra al lado de la vista previa el subtítulo activo, si es válido."""
        current = value / 1000; text = ''
        for cue in self.cues():
            try:
                if float(cue['start']) <= current < float(cue['end']): text = cue['text']; break
            except (TypeError, ValueError): continue
        self.caption.setText(text or 'Subtítulo en este momento: ninguno')

    def export(self, vtt):
        """Valida marcas y exporta sin sobrescribir archivos."""
        ext = 'vtt' if vtt else 'srt'
        folder = project_dir(self.project_id)
        default = str(folder / 'subtitulos' / f'subtitulos.{ext}') if folder else f'subtitulos.{ext}'
        path, _ = QFileDialog.getSaveFileName(self, 'Exportar subtítulos', default, f'Subtítulos (*.{ext})')
        if not path: return
        try: export_subtitles(Path(path), self.cues(), self.duration, vtt); QMessageBox.information(self, 'Subtítulos', 'Subtítulos exportados.')
        except (OSError, ValueError) as exc: QMessageBox.warning(self, 'Error al exportar', str(exc))
    def toggle(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState: self.player.pause(); self.voice.pause(); return
        try:
            validate_clip(self.start.value(), self.end.value(), self.duration)
            from app.services.synchronization.timeline import validate_cuts
            cuts = validate_cuts(self.cut_values(), self.start.value(), self.end.value())
            voice_duration = self.voice.duration() / 1000
            if voice_duration and any(a < self.offset.value() + voice_duration and b > self.offset.value() for a, b in cuts):
                raise ValueError('Un corte atraviesa la locución. Ajustalo para no cortar palabras.')
        except ValueError as exc: QMessageBox.warning(self, 'Recorte inválido', str(exc)); return
        if not self.source or not Path(self.source).is_file(): QMessageBox.warning(self, 'Video', 'No se encuentra el video original.'); return
        pos = self.player.position() / 1000
        if pos < self.start.value() or pos >= self.end.value(): self.player.setPosition(round(self.start.value() * 1000))
        self.player.play(); self.sync_audio()
    def seek_to(self, value): self.player.setPosition(value); self.sync_audio(force=True)
    def position_changed(self, value):
        if not self.seek.isSliderDown(): self.seek.setValue(value)
        self.overview.position = value / 1000; self.overview.update()
        self.clock.setText(f'{value/1000:.2f} s'); self.update_caption(value)
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            for cut in self.cut_values():
                try:
                    if float(cut['start']) <= value / 1000 < float(cut['end']): self.player.setPosition(round(float(cut['end'])*1000)); return
                except (ValueError, TypeError): continue
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState and value >= self.end.value() * 1000:
            self.player.pause(); self.voice.pause()
    def sync_audio(self, force=False):
        """Mantiene la vista previa aproximadamente alineada al video."""
        if self.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState: return
        target = self.player.position() - round(self.offset.value() * 1000)
        if target < 0 or (self.voice.duration() and target >= self.voice.duration()):
            if self.voice.playbackState() == QMediaPlayer.PlaybackState.PlayingState: self.voice.pause()
            return
        if self.voice.source().isEmpty(): return
        if force or abs(self.voice.position() - target) > 300: self.voice.setPosition(target)
        if self.voice.playbackState() != QMediaPlayer.PlaybackState.PlayingState: self.voice.play()
    def reject(self):
        if self.subtitle_process: QMessageBox.information(self, 'Transcripción en curso', 'Cancelá la generación y esperá antes de cerrar.'); return
        self.sync_timer.stop(); self.save_timer.stop(); self.save(); self.player.stop(); self.voice.stop(); super().reject()
    def closeEvent(self, event):
        if self.subtitle_process: QMessageBox.information(self, 'Transcripción en curso', 'Cancelá la generación y esperá antes de cerrar.'); event.ignore(); return
        self.sync_timer.stop(); self.save_timer.stop(); self.save(); self.player.stop(); self.voice.stop(); event.accept()
