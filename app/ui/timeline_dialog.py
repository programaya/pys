"""Editor inicial de sincronización y subtítulos con vista previa local."""
from __future__ import annotations
import json
import sys
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Qt, QUrl, Slot
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QStyle, QStyleOptionSlider
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QSlider, QTableWidget, QTableWidgetItem, QVBoxLayout)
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


class TimelineDialog(QDialog):
    """Guarda recorte, posición de locución y subtítulos sin tocar los originales."""
    def __init__(self, store: Store, project_id: int, parent=None):
        super().__init__(parent); self.store = store; self.project_id = project_id; self.loading = True; self.subtitle_process = None; self.subtitle_buffer = b''; self.subtitle_result = None; self.subtitle_error = None; self.subtitle_cancelled = False
        self.setWindowTitle('Edición y sincronización'); self.resize(1050, 750)
        row = store.get(project_id); self.source = row['source']; self.narration = json.loads(row['narration']); self.data = json.loads(row['timeline']); metadata = json.loads(row['metadata'])
        try: self.duration = float(metadata.get('format', {}).get('duration', 0))
        except (TypeError, ValueError): self.duration = 0
        self.duration = max(0, self.duration)
        layout = QVBoxLayout(self)
        label = QLabel('Vista previa: audio original silenciado. Los tiempos corresponden al video original; verificá la locución y los subtítulos antes de exportar.'); label.setWordWrap(True); layout.addWidget(label)
        warning = QLabel()
        narration_path = self.narration.get('path', '')
        if not narration_path or not Path(narration_path).is_file(): warning.setText('No hay locución accesible; podés ajustar el video y los subtítulos manualmente.')
        elif self.narration.get('script_hash') and self.narration['script_hash'] != script_hash(row['script']): warning.setText('El libreto cambió desde que se generó la locución. Revisá la sincronización.')
        layout.addWidget(warning)
        self.video = QVideoWidget(); self.video.setMinimumHeight(220); layout.addWidget(self.video, 1)
        self.caption = QLabel(''); self.caption.setAlignment(Qt.AlignmentFlag.AlignCenter); self.caption.setWordWrap(True); self.caption.setStyleSheet('background:#202b3a;color:white;padding:6px'); layout.addWidget(self.caption)
        self.player = QMediaPlayer(self); self.original_audio = QAudioOutput(self); self.original_audio.setMuted(True); self.player.setAudioOutput(self.original_audio); self.player.setVideoOutput(self.video)
        self.voice = QMediaPlayer(self); self.voice_audio = QAudioOutput(self); self.voice_audio.setVolume(.8); self.voice.setAudioOutput(self.voice_audio)
        self.player.errorOccurred.connect(lambda code, msg: QMessageBox.warning(self, 'Video', msg) if msg else None); self.voice.errorOccurred.connect(lambda code, msg: QMessageBox.warning(self, 'Locución', msg) if msg else None)
        if self.source and Path(self.source).is_file(): self.player.setSource(QUrl.fromLocalFile(self.source))
        if narration_path and Path(narration_path).is_file(): self.voice.setSource(QUrl.fromLocalFile(narration_path))
        transport = QHBoxLayout(); layout.addLayout(transport)
        play = QPushButton('Reproducir / pausar'); play.clicked.connect(self.toggle); transport.addWidget(play)
        self.seek = MarkerSlider(); self.seek.setRange(0, int(self.duration * 1000)); self.seek.sliderMoved.connect(self.seek_to); transport.addWidget(self.seek, 1)
        self.clock = QLabel('0,00 s'); transport.addWidget(self.clock)
        marks = QHBoxLayout(); layout.addLayout(marks)
        for title, action in [('Fijar inicio aquí', self.mark_start), ('Fijar fin aquí', self.mark_end), ('Inicio de corte aquí', self.mark_cut_start), ('Fin de corte aquí', self.mark_cut_end)]:
            button = QPushButton(title); button.clicked.connect(action); marks.addWidget(button)
        legend = QLabel('Marcas: verde = inicio · rojo = fin · naranja = intervalos a quitar. Mové el cursor y fijá cada marca.'); legend.setWordWrap(True); layout.addWidget(legend)
        self.player.positionChanged.connect(self.position_changed)
        fields = QFormLayout(); layout.addLayout(fields)
        self.start = self.make_time(self.data.get('start', 0)); self.end = self.make_time(self.data.get('end', self.duration)); self.offset = self.make_time(self.data.get('offset', 0))
        fields.addRow('Inicio del recorte (s):', self.start); fields.addRow('Fin del recorte (s):', self.end); fields.addRow('Inicio de la locución en el video (s):', self.offset)
        self.comparison = QLabel(); self.comparison.setWordWrap(True); fields.addRow('Comparación:', self.comparison); self.voice.durationChanged.connect(self.update_comparison)
        layout.addWidget(QLabel('Intervalos para quitar (segundos del video original; no deben atravesar la locución ni los subtítulos):'))
        self.cuts = QTableWidget(0, 2); self.cuts.setHorizontalHeaderLabels(['Inicio (s)', 'Fin (s)']); self.cuts.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.cuts.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.cuts.setMaximumHeight(120); layout.addWidget(self.cuts)
        for cut in self.data.get('cuts', []): self.append_cut(str(cut.get('start', '')), str(cut.get('end', '')))
        cut_buttons = QHBoxLayout(); layout.addLayout(cut_buttons)
        for title, fn in [('Marcar intervalo a quitar', self.add_cut), ('Quitar marca de corte', self.remove_cut)]:
            button = QPushButton(title); button.clicked.connect(fn); cut_buttons.addWidget(button)
        layout.addWidget(QLabel('Subtítulos · segundos del video original; revisá texto y tiempos de la locución.'))
        self.table = QTableWidget(0, 3); self.table.setHorizontalHeaderLabels(['Inicio (s)', 'Fin (s)', 'Texto']); self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch); self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); layout.addWidget(self.table, 1)
        for cue in self.data.get('cues', []): self.append_cue(str(cue.get('start', '')), str(cue.get('end', '')), str(cue.get('text', '')))
        auto = QHBoxLayout(); layout.addLayout(auto)
        self.subtitle_model = QComboBox()
        for name, size in [('tiny', '≈ 80 MB'), ('base', '≈ 150 MB'), ('small', '≈ 500 MB'), ('medium', '≈ 1,5 GB')]: self.subtitle_model.addItem(f'{name} ({size})', name)
        auto.addWidget(QLabel('Modelo local:')); auto.addWidget(self.subtitle_model)
        self.generate_btn = QPushButton('Generar desde locución'); self.generate_btn.clicked.connect(self.generate_subtitles); auto.addWidget(self.generate_btn)
        self.cancel_subtitles_btn = QPushButton('Cancelar generación'); self.cancel_subtitles_btn.setEnabled(False); self.cancel_subtitles_btn.clicked.connect(self.cancel_subtitles); auto.addWidget(self.cancel_subtitles_btn)
        buttons = QHBoxLayout(); layout.addLayout(buttons); self.cue_buttons = []
        for text, action in [('Agregar subtítulo', self.add_cue), ('Quitar subtítulo', self.remove_cue), ('Exportar SRT', lambda: self.export(False)), ('Exportar VTT', lambda: self.export(True))]:
            button = QPushButton(text); button.clicked.connect(action); buttons.addWidget(button); self.cue_buttons.append(button)
        self.state = QLabel(''); layout.addWidget(self.state)
        self.save_timer = QTimer(self); self.save_timer.setSingleShot(True); self.save_timer.setInterval(400); self.save_timer.timeout.connect(self.save)
        for control in (self.start, self.end, self.offset): control.valueChanged.connect(self.changed)
        self.table.itemChanged.connect(self.changed); self.cuts.itemChanged.connect(self.changed); self.loading = False; self.update_comparison(); self.update_markers()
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
        if not self.loading: self.save_timer.start(); self.update_comparison(); self.update_caption(self.player.position()); self.update_markers()
    def save(self):
        """Persiste valores editados, incluso subtítulos incompletos."""
        try:
            self.store.update(self.project_id, timeline={'start': self.start.value(), 'end': self.end.value(), 'offset': self.offset.value(), 'cues': self.cues(), 'cuts': self.cut_values()}); self.state.setText('Cambios guardados.')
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
        self.caption.setText(text)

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
