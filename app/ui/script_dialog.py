"""Editor de transcripción y libreto, con procesamiento en segundo plano."""
from __future__ import annotations
import json
import logging
import sys
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, Slot
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QProgressBar, QPushButton, QSplitter, QTextEdit, QVBoxLayout, QWidget)
from app.services.script import estimate, pause_marker, scene_marker
from app.ui.ai_dialog import AiDialog
from app.ui.spelling import SpellTextEdit
from app.utils.workers import worker_command
from app.store import Store, project_dir


class ScriptDialog(QDialog):
    """Edita y guarda el libreto sin modificar la transcripción original."""
    def __init__(self, store: Store, project_id: int, parent=None):
        super().__init__(parent); self.store = store; self.project_id = project_id; self.process = None; self.output_buffer = b''; self.process_error = None; self.result_received = False; self.pending_result = None; self.cancelling = False
        self.setWindowTitle('Transcripción y libreto'); self.resize(1000, 680)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Transcripción local en español · el libreto se guarda automáticamente'))
        tools = QHBoxLayout(); layout.addLayout(tools)
        self.models = QComboBox()
        for name, size in [('tiny', '≈ 80 MB'), ('base', '≈ 150 MB'), ('small', '≈ 500 MB'), ('medium', '≈ 1,5 GB')]: self.models.addItem(f'{name} ({size})', name)
        tools.addWidget(QLabel('Modelo:')); tools.addWidget(self.models)
        self.start_button = QPushButton('Transcribir video'); self.start_button.clicked.connect(self.start); tools.addWidget(self.start_button)
        self.cancel_button = QPushButton('Cancelar transcripción'); self.cancel_button.setEnabled(False); self.cancel_button.clicked.connect(self.cancel); tools.addWidget(self.cancel_button)
        self.progress = QProgressBar(); self.progress.setValue(0); layout.addWidget(self.progress)
        self.message = QLabel('La primera ejecución puede requerir descargar el modelo.'); layout.addWidget(self.message)
        split = QSplitter(); layout.addWidget(split, 1)
        left = QWidget(); lv = QVBoxLayout(left); lv.addWidget(QLabel('Transcripción original (solo lectura)')); self.original = QTextEdit(); self.original.setReadOnly(True); lv.addWidget(self.original); split.addWidget(left)
        right = QWidget(); rv = QVBoxLayout(right); rv.addWidget(QLabel('Libreto definitivo')); self.script = SpellTextEdit(); rv.addWidget(self.script); split.addWidget(right)
        self.spell_status = QLabel('Ortografía: español de Argentina; clic derecho para sugerencias.' if self.script.checker else 'Ortografía no disponible: falta Hunspell o el diccionario es_AR.')
        rv.addWidget(self.spell_status)
        script_tools = QHBoxLayout(); rv.addLayout(script_tools)
        for title, fn in [('Agregar escena', self.add_scene), ('Agregar pausa', self.add_pause), ('Mejorar libreto…', self.improve_script)]:
            button = QPushButton(title); button.clicked.connect(fn); script_tools.addWidget(button)
        actions = QHBoxLayout(); layout.addLayout(actions)
        for title, fn in [('Copiar transcripción al libreto', self.copy_transcript), ('Importar TXT', self.import_txt), ('Exportar TXT', self.export_txt)]:
            button = QPushButton(title); button.clicked.connect(fn); actions.addWidget(button)
        self.estimate = QLabel(); layout.addWidget(self.estimate)
        row = self.store.get(project_id); self.segments = json.loads(row['transcript']); self.render_segments(); self.script.setPlainText(row['script'])
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(500); self.timer.timeout.connect(self.save_script)
        self.script.textChanged.connect(self.changed); self.changed()

    def render_segments(self):
        """Muestra cada segmento sin alterar el texto reconocido."""
        self.original.setPlainText('\n'.join(f"[{s['start']:.2f} – {s['end']:.2f}] {s['text']}" for s in self.segments))
    def changed(self):
        """Actualiza la estimación y programa el guardado del libreto."""
        words, seconds = estimate(self.script.toPlainText()); self.estimate.setText(f'{words} palabras · duración estimada: {seconds / 60:.1f} min, incluidas las pausas (130 palabras/min)'); self.timer.start()
    def add_scene(self):
        """Inserta un encabezado editable que identifica una nueva escena."""
        title, ok = QInputDialog.getText(self, 'Nueva escena', 'Nombre de la escena:')
        if ok:
            try:
                marker = scene_marker(title)
                cursor = self.script.textCursor()
                if cursor.positionInBlock(): cursor.insertText('\n')
                cursor.insertText(marker + '\n'); self.script.setTextCursor(cursor)
            except ValueError as exc: QMessageBox.warning(self, 'Escena inválida', str(exc))
    def add_pause(self):
        """Inserta una pausa explícita y legible en la posición del cursor."""
        seconds, ok = QInputDialog.getDouble(self, 'Agregar pausa', 'Duración en segundos:', 1.0, 0.1, 60.0, 1)
        if ok: self.script.textCursor().insertText(pause_marker(seconds))
    def improve_script(self):
        """Abre una propuesta opcional sin modificar el libreto hasta aceptarla."""
        text = self.script.toPlainText()
        if not text.strip(): QMessageBox.information(self, 'Mejorar libreto', 'Escribí o copiá primero un libreto.'); return
        dialog = AiDialog(text, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.accepted_text is not None:
            self.script.setPlainText(dialog.accepted_text)
    def save_script(self):
        """Guarda el libreto en SQLite; la transcripción permanece independiente."""
        try: self.store.update(self.project_id, script=self.script.toPlainText())
        except Exception as exc: logging.exception('Error al guardar libreto'); QMessageBox.warning(self, 'Error al guardar', str(exc))
    def start(self):
        """Solicita consentimiento antes de permitir descarga y lanza el trabajo."""
        row = self.store.get(self.project_id)
        if not row['source'] or not Path(row['source']).is_file(): QMessageBox.warning(self, 'Transcripción', 'Importá primero un video accesible.'); return
        info = json.loads(row['metadata'])
        if not any(s.get('codec_type') == 'audio' for s in info.get('streams', [])): QMessageBox.information(self, 'Transcripción', 'El video no tiene audio. Podés escribir o importar el libreto manualmente.'); return
        if self.segments and QMessageBox.question(self, 'Reemplazar transcripción', '¿Reemplazar la transcripción anterior? El libreto no se modificará.') != QMessageBox.StandardButton.Yes: return
        choice = QMessageBox(self); choice.setWindowTitle('Modelo de transcripción'); choice.setText(f"Modelo {self.models.currentText()}. Si no está en caché, ¿permitís descargarlo de Hugging Face? La transcripción se realiza localmente; el video no se envía.")
        download = choice.addButton('Permitir descarga', QMessageBox.ButtonRole.YesRole); local = choice.addButton('Solo modelo descargado', QMessageBox.ButtonRole.NoRole); choice.addButton('Cancelar', QMessageBox.ButtonRole.RejectRole); choice.exec()
        if choice.clickedButton() not in (download, local): return
        self.progress.setRange(0, 0); self.message.setText('Iniciando el proceso de transcripción…'); self.start_button.setEnabled(False); self.cancel_button.setEnabled(True)
        self.output_buffer = b''; self.process_error = None; self.result_received = False; self.pending_result = None; self.cancelling = False
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(Path(__file__).resolve().parents[2]))
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.readyReadStandardError.connect(self.read_error)
        self.process.errorOccurred.connect(self.process_failed)
        self.process.finished.connect(self.process_finished)
        mode = 'download' if choice.clickedButton() == download else 'local'
        program, args = worker_command('transcription', row['source'], self.models.currentData(), mode); self.process.start(program, args)

    @Slot()
    def read_output(self):
        """Recibe eventos JSON completos y actualiza la interfaz en el hilo Qt."""
        self.output_buffer += bytes(self.process.readAllStandardOutput())
        while b'\n' in self.output_buffer:
            line, self.output_buffer = self.output_buffer.split(b'\n', 1)
            prefix = b'PROGRAMAYA_EVENT:'
            if not line.startswith(prefix):
                continue
            try:
                event = json.loads(line[len(prefix):]); kind, value = event['type'], event['value']
                if kind == 'stage': self.message.setText(value)
                elif kind == 'progress': self.progress.setRange(0, 100); self.progress.setValue(int(value))
                elif kind == 'result':
                    if not self.cancelling:
                        self.pending_result = value; self.result_received = True
                elif kind == 'error': self.process_error = str(value)
            except (ValueError, KeyError, TypeError, OSError) as exc:
                logging.exception('Error al procesar la transcripción')
                self.process_error = str(exc)
            except Exception as exc:
                logging.exception('Error al guardar la transcripción')
                self.process_error = str(exc)

    @Slot()
    def read_error(self):
        """Registra que hubo diagnósticos sin guardar rutas ni contenido privado."""
        if bytes(self.process.readAllStandardError()):
            logging.warning('El proceso de transcripción informó un diagnóstico.')

    @Slot(QProcess.ProcessError)
    def process_failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.process_error = 'No se pudo iniciar el proceso de transcripción.'
            self.process_finished(-1, QProcess.ExitStatus.CrashExit)

    @Slot(int, QProcess.ExitStatus)
    def process_finished(self, exit_code, exit_status):
        """Finaliza la operación y muestra errores, cancelación o éxito."""
        if self.process is None: return
        self.read_output(); self.read_error()
        self.progress.setRange(0, 100)
        if not self.cancelling and self.result_received and exit_code == 0:
            try:
                self.store.update(self.project_id, transcript=self.pending_result, status='Transcripción realizada')
                self.segments = self.pending_result; self.render_segments()
            except Exception as exc:
                logging.exception('Error al guardar la transcripción')
                self.process_error = str(exc); self.result_received = False
        if self.cancelling:
            self.progress.setValue(0); self.message.setText('Transcripción cancelada; no se guardaron resultados parciales.')
        elif self.result_received and exit_code == 0:
            self.progress.setValue(100); self.message.setText('Transcripción terminada. El libreto no se modificó.')
        else:
            self.progress.setValue(0); self.message.setText('No se pudo transcribir.')
            error = self.process_error or 'El proceso terminó inesperadamente. Revisá la conexión, los recursos y el modelo seleccionado.'
            QMessageBox.warning(self, 'Error de transcripción', error)
        self.process.deleteLater(); self.process = None
        self.start_button.setEnabled(True); self.cancel_button.setEnabled(False)

    def cancel(self):
        """Interrumpe el proceso; no guarda resultados parciales."""
        if self.process:
            self.cancelling = True; self.message.setText('Cancelando…'); self.cancel_button.setEnabled(False)
            self.process.terminate()
            process = self.process
            QTimer.singleShot(3000, lambda: process.kill() if self.process is process and process.state() != QProcess.ProcessState.NotRunning else None)
    def copy_transcript(self):
        if self.script.toPlainText().strip() and QMessageBox.question(self, 'Reemplazar libreto', '¿Reemplazar el libreto actual con la transcripción?') != QMessageBox.StandardButton.Yes: return
        self.script.setPlainText('\n'.join(s['text'] for s in self.segments))
    def import_txt(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Importar libreto', '', 'Texto UTF-8 (*.txt)')
        if path:
            if self.script.toPlainText().strip() and QMessageBox.question(self, 'Reemplazar libreto', '¿Reemplazar el libreto actual?') != QMessageBox.StandardButton.Yes: return
            try: self.script.setPlainText(Path(path).read_text(encoding='utf-8-sig'))
            except (OSError, UnicodeError) as exc: QMessageBox.warning(self, 'Error al importar', str(exc))
    def export_txt(self):
        folder = project_dir(self.project_id)
        default = str(folder / 'materiales' / 'libreto.txt') if folder else ''
        path, _ = QFileDialog.getSaveFileName(self, 'Exportar libreto', default, 'Texto UTF-8 (*.txt)')
        if path:
            source = self.store.get(self.project_id)['source']
            if source and Path(path).resolve() == Path(source).resolve():
                QMessageBox.warning(self, 'Error al exportar', 'No se puede sobrescribir el video original.'); return
            try: Path(path).write_text(self.script.toPlainText(), encoding='utf-8')
            except OSError as exc: QMessageBox.warning(self, 'Error al exportar', str(exc))
    def reject(self):
        """Impide que Escape cierre el diálogo mientras el trabajador está activo."""
        if self.process:
            QMessageBox.information(self, 'Transcripción en curso', 'Cancelá la transcripción y esperá a que termine antes de cerrar.')
            return
        self.timer.stop(); self.save_script(); super().reject()
    def closeEvent(self, event):
        if self.process: QMessageBox.information(self, 'Transcripción en curso', 'Cancelá la transcripción y esperá a que termine antes de cerrar.'); event.ignore(); return
        self.timer.stop(); self.save_script(); event.accept()
