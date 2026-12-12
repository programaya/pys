"""Selección, generación e importación de locuciones para un proyecto."""
from __future__ import annotations
import json
import sys
import uuid
from pathlib import Path
from PySide6.QtCore import QProcess, QTimer, QUrl, Qt, Slot
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QSlider, QSpinBox, QSplitter, QVBoxLayout, QWidget)
from app.services.tts.core import scenes, script_hash
from app.utils.workers import worker_command
from app.store import Store, data_dir, project_dir


class VoiceDialog(QDialog):
    """Genera, escucha e importa locuciones sin modificar los originales."""
    def __init__(self, store: Store, project_id: int, parent=None):
        super().__init__(parent); self.store = store; self.project_id = project_id; self.process = None; self.buffer = b''; self.job = None; self.result = None; self.error = None; self.cancelling = False
        self.setWindowTitle('Locución'); self.resize(760, 650)
        layout = QVBoxLayout(self)
        title = QLabel('Locución'); title.setObjectName('sectionTitle'); layout.addWidget(title)
        notice = QLabel('Edge TTS es experimental y no oficial. Requiere Internet y envía el texto al proveedor; su uso y disponibilidad no están garantizados. Revisá sus condiciones para uso comercial.')
        notice.setWordWrap(True); layout.addWidget(notice)
        columns = QSplitter(Qt.Orientation.Horizontal); layout.addWidget(columns, 1)
        settings = QGroupBox('Configuración de voz'); columns.addWidget(settings); form = QFormLayout(settings)
        self.provider = QLabel('Edge TTS experimental · español de Argentina'); form.addRow('Proveedor:', self.provider)
        self.voice = QComboBox(); self.voice.addItem('Elena · voz femenina argentina', 'es-AR-ElenaNeural'); self.voice.addItem('Tomás · voz masculina argentina', 'es-AR-TomasNeural'); form.addRow('Voz:', self.voice)
        self.rate = QSpinBox(); self.rate.setRange(-50, 50); self.rate.setValue(-10); self.rate.setSuffix(' %'); form.addRow('Velocidad:', self.rate)
        self.pitch = QSpinBox(); self.pitch.setRange(-50, 50); self.pitch.setSuffix(' Hz'); form.addRow('Tono:', self.pitch)
        self.volume = QSpinBox(); self.volume.setRange(-50, 50); self.volume.setSuffix(' %'); form.addRow('Volumen de síntesis:', self.volume)
        self.pause = QDoubleSpinBox(); self.pause.setRange(0, 10); self.pause.setSingleStep(.1); self.pause.setValue(.3); self.pause.setSuffix(' s'); form.addRow('Pausa entre párrafos:', self.pause)
        self.scene = QComboBox(); self.script = store.get(project_id)['script']; self.scenes = scenes(self.script)
        for title, _ in self.scenes: self.scene.addItem(title)
        form.addRow('Escena para regenerar:', self.scene)
        output_panel = QWidget(); output_layout = QVBoxLayout(output_panel); columns.addWidget(output_panel); columns.setSizes([360, 540])
        generation = QGroupBox('Muestra y generación'); output_layout.addWidget(generation); generation_layout = QVBoxLayout(generation)
        guide = QLabel('Escuchá una muestra antes de generar la locución completa.'); guide.setWordWrap(True); generation_layout.addWidget(guide)
        row = QHBoxLayout(); generation_layout.addLayout(row)
        for index, (title, fn) in enumerate([('Escuchar muestra', lambda: self.generate('sample')), ('Generar locución completa', lambda: self.generate('full')), ('Regenerar escena', lambda: self.generate('scene')), ('Importar audio externo', self.import_audio)]):
            if index == 2:
                row = QHBoxLayout(); generation_layout.addLayout(row)
            button = QPushButton(title); button.setProperty('role', 'primary' if title == 'Generar locución completa' else 'secondary'); button.clicked.connect(fn); row.addWidget(button)
        self.progress = QProgressBar(); self.progress.hide(); generation_layout.addWidget(self.progress); self.message = QLabel(); self.message.setWordWrap(True); generation_layout.addWidget(self.message)
        self.cancel_btn = QPushButton('Cancelar operación'); self.cancel_btn.setEnabled(False); self.cancel_btn.clicked.connect(self.cancel); generation_layout.addWidget(self.cancel_btn)
        self.audio = QAudioOutput(self); self.player = QMediaPlayer(self); self.player.setAudioOutput(self.audio); self.audio.setVolume(.8)
        self.player.errorOccurred.connect(lambda code, text: QMessageBox.warning(self, 'Reproducción', text) if text else None)
        result = QGroupBox('Locución del proyecto'); result_layout = QVBoxLayout(result); output_layout.addWidget(result)
        controls = QHBoxLayout(); result_layout.addLayout(controls)
        play = QPushButton('Reproducir / pausar'); play.clicked.connect(self.toggle); controls.addWidget(play)
        self.seek = QSlider(); self.seek.setOrientation(Qt.Orientation.Horizontal); self.seek.sliderMoved.connect(self.player.setPosition); controls.addWidget(self.seek)
        self.clock = QLabel('0:00 / 0:00'); controls.addWidget(self.clock)
        result_actions = QHBoxLayout(); result_layout.addLayout(result_actions)
        current_button = QPushButton('Cargar locución del proyecto'); current_button.clicked.connect(self.load_current); result_actions.addWidget(current_button)
        export_button = QPushButton('Exportar locución'); export_button.clicked.connect(self.export_audio); result_actions.addWidget(export_button)
        self.player.durationChanged.connect(lambda value: self.seek.setRange(0, value)); self.player.durationChanged.connect(self.update_clock)
        self.player.positionChanged.connect(lambda value: self.seek.setValue(value) if not self.seek.isSliderDown() else None); self.player.positionChanged.connect(self.update_clock)
        self.current = QLabel(); self.current.setWordWrap(True); result_layout.addWidget(self.current)
        self.load_current()

    def update_clock(self, _value: int = 0) -> None:
        """Muestra posición y duración informadas por el reproductor."""
        def fmt(milliseconds: int) -> str:
            seconds = max(0, milliseconds // 1000)
            return f'{seconds // 60}:{seconds % 60:02d}'
        self.clock.setText(f'{fmt(self.player.position())} / {fmt(self.player.duration())}')

    def load_current(self):
        """Muestra la locución asociada y advierte cambios posteriores de libreto."""
        info = json.loads(self.store.get(self.project_id)['narration']); path = info.get('path', '')
        if path and Path(path).is_file():
            self.player.setSource(QUrl.fromLocalFile(path))
            stale = info.get('script_hash') and info['script_hash'] != script_hash(self.script)
            self.current.setText(f'Locución del proyecto: {path}' + ('\nEl libreto cambió después de generarla; revisá o regenerá la locución.' if stale else ''))
        else: self.current.setText('Todavía no hay una locución asociada al proyecto.' if not path else 'No se encuentra el archivo de locución: ' + path)

    def generate(self, kind: str):
        """Solicita consentimiento y prepara el trabajo de muestra, escena o libreto."""
        if self.process: return
        if kind == 'full' and json.loads(self.store.get(self.project_id)['narration']).get('path'):
            if QMessageBox.question(self, 'Reemplazar locución', '¿Reemplazar la locución asociada al proyecto? Los archivos existentes se conservarán.') != QMessageBox.StandardButton.Yes: return
        if kind != 'sample' and not self.scenes: QMessageBox.warning(self, 'Locución', 'El libreto no contiene texto para locutar.'); return
        text = 'Hola, te doy la bienvenida a este tutorial de ProgramaYa.' if kind == 'sample' else (self.scenes[self.scene.currentIndex()][1] if kind == 'scene' else self.script)
        label = 'una muestra de texto' if kind == 'sample' else ('el texto de la escena seleccionada' if kind == 'scene' else 'el libreto completo')
        if QMessageBox.question(self, 'Confirmar envío', f'Se enviará {label} por Internet a Edge TTS, un proveedor experimental no oficial. ¿Continuar?') != QMessageBox.StandardButton.Yes: return
        root = data_dir() / 'narration'; folder = project_dir(self.project_id); output = (folder / 'audio' if folder else root / 'audio') / f'{uuid.uuid4().hex}.wav'
        job = {'type': kind, 'script': text, 'cache': str(root / 'cache'), 'output': str(output), 'voice': self.voice.currentData(), 'rate': self.rate.value(), 'pitch': self.pitch.value(), 'volume': self.volume.value(), 'paragraph_pause': self.pause.value(), 'force': kind == 'scene'}
        self.start_job(job)

    def import_audio(self):
        """Selecciona un archivo externo, cuya pista se verificará con FFprobe."""
        if self.process: return
        path, _ = QFileDialog.getOpenFileName(self, 'Importar locución', '', 'Audio (*.wav *.mp3 *.m4a *.aac *.ogg *.flac *.opus);;Todos los archivos (*)')
        if path:
            if json.loads(self.store.get(self.project_id)['narration']).get('path') and QMessageBox.question(self, 'Reemplazar locución', '¿Reemplazar la locución asociada al proyecto? Los archivos existentes se conservarán.') != QMessageBox.StandardButton.Yes: return
            self.start_job({'type': 'probe', 'path': path})

    def export_audio(self):
        """Copia la locución asociada a un destino nuevo sin sobrescribir."""
        if self.process: return
        source = json.loads(self.store.get(self.project_id)['narration']).get('path', '')
        if not source or not Path(source).is_file(): QMessageBox.warning(self, 'Exportar', 'No hay una locución accesible en el proyecto.'); return
        path, _ = QFileDialog.getSaveFileName(self, 'Exportar locución', 'locucion' + Path(source).suffix, 'Todos los archivos (*)')
        if path: self.start_job({'type': 'export', 'path': source, 'output': path})

    def start_job(self, job):
        """Envía el trabajo por stdin para no exponer el libreto en argumentos."""
        self.job = job; self.result = None; self.error = None; self.cancelling = False; self.buffer = b''
        self.progress.show(); self.progress.setRange(0, 0); self.message.setText('Procesando…'); self.cancel_btn.setEnabled(True)
        self.process = QProcess(self); self.process.setWorkingDirectory(str(Path(__file__).resolve().parents[2])); self.process.readyReadStandardOutput.connect(self.read_output); self.process.readyReadStandardError.connect(self.read_error); self.process.errorOccurred.connect(self.process_error); self.process.finished.connect(self.process_finished)
        self.process.started.connect(self.send_job)
        program, args = worker_command('tts'); self.process.start(program, args)

    @Slot()
    def send_job(self):
        """Entrega la solicitud después de que se abra el canal del proceso."""
        self.process.write(json.dumps(self.job, ensure_ascii=False).encode('utf-8'))
        self.process.closeWriteChannel()

    @Slot()
    def read_output(self):
        self.buffer += bytes(self.process.readAllStandardOutput())
        while b'\n' in self.buffer:
            line, self.buffer = self.buffer.split(b'\n', 1); prefix = b'PROGRAMAYA_TTS:'
            if not line.startswith(prefix): continue
            try:
                event = json.loads(line[len(prefix):]); kind = event['type']; value = event['value']
                if kind == 'progress': self.progress.setRange(0, value[1]); self.progress.setValue(value[0]); self.message.setText(f'Fragmentos procesados: {value[0]} de {value[1]}')
                elif kind == 'result': self.result = value
                elif kind == 'error': self.error = value
            except (ValueError, KeyError, TypeError): self.error = 'El proceso devolvió una respuesta inválida.'
    @Slot()
    def read_error(self): self.process.readAllStandardError()
    @Slot(QProcess.ProcessError)
    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart: self.error = 'No se pudo iniciar el proceso.'; self.process_finished(-1, QProcess.ExitStatus.CrashExit)
    @Slot(int, QProcess.ExitStatus)
    def process_finished(self, code, status):
        if not self.process: return
        self.read_output(); self.read_error(); self.progress.setRange(0, 100); self.progress.setValue(0); self.progress.hide()
        if self.cancelling: self.message.setText('Operación cancelada.')
        elif code == 0 and self.result:
            path = self.result['path']; kind = self.job['type']
            if kind == 'export':
                self.message.setText('Locución exportada: ' + path)
            elif kind in ('full', 'probe'):
                info = {'path': path, 'kind': 'externa' if kind == 'probe' else 'edge-tts', 'script_hash': script_hash(self.script) if kind == 'full' else None}
                try: self.store.update(self.project_id, narration=info, status='Locución generada'); self.load_current(); self.message.setText('Locución asociada al proyecto.')
                except Exception as exc: QMessageBox.warning(self, 'Error al guardar', str(exc))
            else:
                self.player.setSource(QUrl.fromLocalFile(path)); self.player.play()
                self.message.setText('Reproduciendo muestra.' if kind == 'sample' else 'Escena regenerada y guardada en caché. Generá la locución completa para actualizarla.')
        else:
            self.message.setText('No se pudo completar la operación.'); QMessageBox.warning(self, 'Error de locución', self.error or 'El proceso terminó inesperadamente. Revisá la conexión y el proveedor.')
        self.process.deleteLater(); self.process = None; self.cancel_btn.setEnabled(False)
    def cancel(self):
        if self.process:
            self.cancelling = True; self.message.setText('Cancelando…'); self.process.terminate(); process = self.process
            QTimer.singleShot(3000, lambda: process.kill() if self.process is process and process.state() != QProcess.ProcessState.NotRunning else None)
    def toggle(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState: self.player.pause()
        else: self.player.play()
    def reject(self):
        if self.process: QMessageBox.information(self, 'Operación en curso', 'Cancelá la operación y esperá antes de cerrar.'); return
        self.player.stop(); super().reject()
    def closeEvent(self, event):
        if self.process: QMessageBox.information(self, 'Operación en curso', 'Cancelá la operación y esperá antes de cerrar.'); event.ignore()
        else: self.player.stop(); event.accept()
