"""Opciones y seguimiento de la exportación final mediante un proceso aislado."""
from __future__ import annotations
import json
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import QProcess, Qt, QUrl, Slot
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSpinBox, QTabWidget, QVBoxLayout, QWidget)
from app.services.tts.core import script_hash
from app.utils.workers import worker_command
from app.store import Store, project_dir


class ExportDialog(QDialog):
    """Configura MP4 y controla progreso, cancelación y resultado."""
    def __init__(self, store: Store, project_id: int, parent=None):
        super().__init__(parent); self.store = store; self.project_id = project_id; self.process = None; self.buffer = b''; self.result = None; self.error = None; self.cancelling = False; self.last_path = ''; self.preview_dir = tempfile.TemporaryDirectory(prefix='programaya-preview-'); self.preview_mode = False; self.preview_count = 0
        self.row = store.get(project_id); self.timeline = json.loads(self.row['timeline']); self.narration = json.loads(self.row['narration']); meta = json.loads(self.row['metadata'])
        try: self.duration = float(meta.get('format', {}).get('duration', 0))
        except (TypeError, ValueError): self.duration = 0
        self.setWindowTitle('Exportar videotutorial'); self.resize(720, 480); layout = QVBoxLayout(self)
        note = QLabel('Se exporta el recorte y la locución configurados en Edición y sincronización. La voz original queda silenciada.'); note.setWordWrap(True); layout.addWidget(note)
        sections = QTabWidget(); layout.addWidget(sections, 1)
        def section(title: str) -> QFormLayout:
            """Crea una sección desplazable sin alterar sus controles."""
            scroll = QScrollArea(); scroll.setWidgetResizable(True); content = QWidget(); content.setObjectName('exportSection'); scroll.setWidget(content); sections.addTab(scroll, title)
            return QFormLayout(content)
        form = section('Archivo')
        self.destination = QLineEdit(); choose = QPushButton('Elegir archivo…'); choose.clicked.connect(self.choose_file); dest_row = QHBoxLayout(); dest_row.addWidget(self.destination); dest_row.addWidget(choose); form.addRow('Destino MP4:', dest_row)
        self.resolution = QComboBox(); self.resolution.addItem('Resolución original', 'original'); self.resolution.addItem('Hasta Full HD, sin ampliar', '1080'); form.addRow('Resolución:', self.resolution)
        self.quality = QComboBox(); self.quality.addItem('Alta (archivo más grande)', 19); self.quality.addItem('Equilibrada', 23); self.quality.addItem('Compacta', 28); self.quality.setCurrentIndex(1); form.addRow('Calidad:', self.quality)
        self.fps = QComboBox(); self.fps.addItem('Original', 0)
        for number in (24, 25, 30, 60): self.fps.addItem(str(number), number)
        form.addRow('Fotogramas por segundo:', self.fps)
        form = section('Introducción y cierre')
        presentation = json.loads(self.row['presentation'])
        # Las versiones anteriores permitían guardar archivos con la pantalla
        # desactivada sin avisar. Recuperar esas selecciones al abrir el editor.
        if not presentation.get('card_activation_version'):
            for key in ('intro', 'outro'):
                if presentation.get(f'{key}_image') or presentation.get(f'{key}_video'):
                    presentation[f'{key}_enabled'] = True
        self.intro_enabled = QCheckBox('Pantalla de introducción'); self.intro_enabled.setChecked(presentation.get('intro_enabled', False)); form.addRow('', self.intro_enabled)
        self.intro_text = QLineEdit(presentation.get('intro_text', self.row['name'])); self.intro_text.setMaxLength(120); form.addRow('Texto de la pantalla de introducción:', self.intro_text)
        self.card_background = QLineEdit(presentation.get('card_background', '#1b2b46')); self.card_background.setReadOnly(True)
        self.card_text_background = QLineEdit(presentation.get('card_text_background', '')); self.card_text_background.setReadOnly(True)
        for label, field in (('Color de fondo de introducción y cierre:', self.card_background), ('Fondo del texto de introducción y cierre:', self.card_text_background)):
            row = QHBoxLayout(); row.addWidget(field); button = QPushButton('Elegir color…'); button.clicked.connect(lambda checked=False, target=field: self.choose_color(target)); row.addWidget(button)
            if field is self.card_text_background:
                clear = QPushButton('Sin fondo'); clear.clicked.connect(field.clear); row.addWidget(clear)
            form.addRow(label, row)
        self.intro_duration = QDoubleSpinBox(); self.intro_duration.setRange(.5, 10); self.intro_duration.setValue(presentation.get('intro_duration', 3)); self.intro_duration.setSuffix(' s'); form.addRow('Duración introducción:', self.intro_duration)
        self.outro_enabled = QCheckBox('Pantalla de cierre'); self.outro_enabled.setChecked(presentation.get('outro_enabled', False)); form.addRow('', self.outro_enabled)
        self.outro_text = QLineEdit(presentation.get('outro_text', 'Gracias por acompañarnos')); self.outro_text.setMaxLength(120); form.addRow('Texto de cierre:', self.outro_text)
        self.outro_duration = QDoubleSpinBox(); self.outro_duration.setRange(.5, 10); self.outro_duration.setValue(presentation.get('outro_duration', 3)); self.outro_duration.setSuffix(' s'); form.addRow('Duración cierre:', self.outro_duration)
        self.card_media = {}
        for key, label in (('intro', 'Introducción'), ('outro', 'Cierre')):
            self.card_media[key] = {}
            for kind, title in (('image', 'Imagen'), ('video', 'Video')):
                field = QLineEdit(presentation.get(f'{key}_{kind}', '')); field.setReadOnly(True)
                choose_media = QPushButton('Elegir…'); clear_media = QPushButton('Quitar')
                choose_media.clicked.connect(lambda checked=False, target=field, media_kind=kind, section=key: self.choose_card_media(target, media_kind, section))
                clear_media.clicked.connect(field.clear)
                media_row = QHBoxLayout(); media_row.addWidget(field, 1); media_row.addWidget(choose_media); media_row.addWidget(clear_media)
                form.addRow(f'{label} · {title.lower()}:', media_row); self.card_media[key][kind] = field
        media_note = QLabel('Elegir un archivo activa automáticamente la pantalla correspondiente. Si elegís imagen y video, se muestra primero la imagen y después el video completo, sin su audio. La duración indicada corresponde a la imagen o a la pantalla solo con texto.'); media_note.setWordWrap(True); form.addRow('', media_note)
        for checkbox, text_field, duration_field in ((self.intro_enabled, self.intro_text, self.intro_duration), (self.outro_enabled, self.outro_text, self.outro_duration)):
            text_field.setEnabled(checkbox.isChecked()); duration_field.setEnabled(checkbox.isChecked())
            checkbox.toggled.connect(text_field.setEnabled); checkbox.toggled.connect(duration_field.setEnabled)
        form = section('Música y sincronización')
        self.music_path = QLineEdit(presentation.get('music_path', '')); self.music_path.setReadOnly(True)
        music_choose = QPushButton('Elegir música…'); music_choose.clicked.connect(self.choose_music)
        music_clear = QPushButton('Quitar'); music_clear.clicked.connect(self.clear_music)
        music_row = QHBoxLayout(); music_row.addWidget(self.music_path, 1); music_row.addWidget(music_choose); music_row.addWidget(music_clear)
        form.addRow('Música de fondo:', music_row)
        self.music_volume = QSpinBox(); self.music_volume.setRange(0, 100); self.music_volume.setSuffix(' %'); self.music_volume.setValue(presentation.get('music_volume', 20)); form.addRow('Volumen de música:', self.music_volume)
        self.music_fade = QDoubleSpinBox(); self.music_fade.setRange(0, 10); self.music_fade.setDecimals(1); self.music_fade.setSingleStep(.5); self.music_fade.setSuffix(' s'); self.music_fade.setValue(presentation.get('music_fade', 0)); self.music_fade.setToolTip('Aplica un fundido de entrada y otro de salida a la música. En videos cortos se limita cada fundido a la mitad de la duración total.'); form.addRow('Fundidos de música:', self.music_fade)
        music_note = QLabel('La música comienza con la introducción y se repite hasta el final. La locución comienza después de la introducción, según su posición en Edición. El volumen recomendado para comenzar es 20 %.'); music_note.setWordWrap(True); form.addRow('', music_note)
        self.music_volume.valueChanged.connect(self.save_music)
        self.music_fade.valueChanged.connect(self.save_music)
        self.extend_frame = QCheckBox('Extender el último fotograma si la locución no entra'); form.addRow('', self.extend_frame)
        form = section('Subtítulos e identidad')
        self.subtitles = QComboBox(); self.subtitles.addItem('Sin subtítulos', 'none'); self.subtitles.addItem('Pista seleccionable', 'selectable'); self.subtitles.addItem('Permanentes sobre la imagen', 'burn'); form.addRow('Subtítulos:', self.subtitles)
        self.subtitle_font = QComboBox(); self.subtitle_font.addItems(['DejaVu Sans', 'DejaVu Serif']); self.subtitle_font.setCurrentText(presentation.get('subtitle_font', 'DejaVu Sans')); form.addRow('Tipografía permanente:', self.subtitle_font)
        self.subtitle_size = QSpinBox(); self.subtitle_size.setRange(12, 36); self.subtitle_size.setValue(presentation.get('subtitle_size', 18)); form.addRow('Tamaño subtítulo:', self.subtitle_size)
        self.subtitle_color = QComboBox(); self.subtitle_color.addItem('Blanco', 'white'); self.subtitle_color.addItem('Amarillo', 'yellow'); self.subtitle_color.setCurrentIndex(max(0, self.subtitle_color.findData(presentation.get('subtitle_color', 'white')))); form.addRow('Color subtítulo:', self.subtitle_color)
        self.subtitle_position = QComboBox(); self.subtitle_position.addItem('Abajo', 'bottom'); self.subtitle_position.addItem('Arriba', 'top'); self.subtitle_position.setCurrentIndex(max(0, self.subtitle_position.findData(presentation.get('subtitle_position', 'bottom')))); form.addRow('Posición subtítulo:', self.subtitle_position)
        self.subtitle_background = QComboBox(); self.subtitle_background.addItem('Contorno', 'outline'); self.subtitle_background.addItem('Fondo oscuro', 'box'); self.subtitle_background.setCurrentIndex(max(0, self.subtitle_background.findData(presentation.get('subtitle_background', 'outline')))); form.addRow('Fondo subtítulo:', self.subtitle_background)
        def enable_style():
            for widget in (self.subtitle_font, self.subtitle_size, self.subtitle_color, self.subtitle_position, self.subtitle_background): widget.setEnabled(self.subtitles.currentData() == 'burn')
        self.subtitles.currentIndexChanged.connect(enable_style); enable_style()
        self.profile = self.store.profile_for(self.row['application']) if self.row['application'] else None
        self.watermark = QCheckBox('Incluir logo del perfil como marca de agua')
        self.watermark.setEnabled(bool(self.profile and self.profile['logo']))
        form.addRow('', self.watermark)
        profile_label = QLabel(f"Perfil: {self.profile['name']}" if self.profile else 'Sin perfil asociado. Configuralo en Perfiles de aplicaciones.')
        profile_label.setWordWrap(True); form.addRow('', profile_label)
        self.settings = QLabel(f"Recorte: {float(self.timeline.get('start', 0)):.2f}–{float(self.timeline.get('end', self.duration)):.2f} s · Locución desde: {float(self.timeline.get('offset', 0)):.2f} s")
        self.settings.setWordWrap(True); layout.addWidget(self.settings)
        self.review = QLabel(); self.review.setWordWrap(True); layout.addWidget(self.review)
        for control in (self.subtitles, self.resolution, self.quality, self.fps):
            control.currentIndexChanged.connect(self.update_review)
        for control in (self.intro_enabled, self.outro_enabled, self.watermark, self.extend_frame):
            control.toggled.connect(self.update_review)
        self.music_path.textChanged.connect(self.update_review)
        self.update_review()
        self.progress = QProgressBar(); layout.addWidget(self.progress); self.message = QLabel(''); self.message.setWordWrap(True); layout.addWidget(self.message)
        controls = QHBoxLayout(); layout.addLayout(controls)
        self.preview_btn = QPushButton('Preparar vista previa'); self.preview_btn.clicked.connect(self.start_preview); controls.addWidget(self.preview_btn)
        self.start_btn = QPushButton('Exportar video MP4'); self.start_btn.setProperty('role', 'primary'); self.start_btn.clicked.connect(self.start); controls.addWidget(self.start_btn)
        self.cancel_btn = QPushButton('Cancelar'); self.cancel_btn.setEnabled(False); self.cancel_btn.clicked.connect(self.cancel); controls.addWidget(self.cancel_btn)
        self.play_btn = QPushButton('Abrir video'); self.play_btn.setEnabled(False); self.play_btn.clicked.connect(self.open_video); controls.addWidget(self.play_btn)
        self.folder_btn = QPushButton('Abrir carpeta'); self.folder_btn.setEnabled(False); self.folder_btn.clicked.connect(self.open_folder); controls.addWidget(self.folder_btn)
        self.summary = QLabel(''); self.summary.setWordWrap(True); layout.addWidget(self.summary)

    def update_review(self, *_args: object) -> None:
        """Resume las opciones actuales y advierte si faltan subtítulos."""
        cues = self.timeline.get('cues', [])
        features = []
        if self.intro_enabled.isChecked(): features.append('introducción')
        if self.outro_enabled.isChecked(): features.append('cierre')
        if self.music_path.text(): features.append('música')
        if self.watermark.isChecked(): features.append('logo')
        if self.extend_frame.isChecked(): features.append('extensión del último fotograma')
        summary = f"Subtítulos: {self.subtitles.currentText()} ({len(cues)} cargados) · "
        summary += 'Incluye: ' + (', '.join(features) if features else 'sin elementos adicionales')
        if self.subtitles.currentData() != 'none' and not cues:
            summary += '\nNo hay subtítulos cargados; agregalos en Edición o elegí «Sin subtítulos».'
        self.review.setText(summary)

    def choose_color(self, field: QLineEdit) -> None:
        """Selecciona un color sólido para el fondo."""
        color = QColorDialog.getColor(QColor(field.text() or '#1b2b46'), self, 'Elegir color')
        if color.isValid(): field.setText(color.name())

    def choose_card_media(self, field: QLineEdit, kind: str, section: str) -> None:
        """Selecciona una imagen o un video sin modificar el archivo original."""
        filters = 'Imágenes (*.png *.jpg *.jpeg *.webp *.bmp);;Todos los archivos (*)' if kind == 'image' else 'Videos (*.mp4 *.mov *.mkv *.webm *.avi);;Todos los archivos (*)'
        path, _ = QFileDialog.getOpenFileName(self, 'Elegir archivo', '', filters)
        if path:
            field.setText(path)
            (self.intro_enabled if section == 'intro' else self.outro_enabled).setChecked(True)

    def save_music(self):
        """Conserva la ruta externa y el volumen sin reemplazar otros ajustes."""
        try:
            presentation = json.loads(self.store.get(self.project_id)['presentation'])
            presentation.update(music_path=self.music_path.text(), music_volume=self.music_volume.value(), music_fade=self.music_fade.value())
            self.store.update(self.project_id, presentation=presentation)
        except Exception as exc: QMessageBox.warning(self, 'Error al guardar música', str(exc))

    def choose_music(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Elegir música de fondo', '', 'Audio (*.mp3 *.wav *.ogg *.flac *.m4a *.aac *.opus);;Todos los archivos (*)')
        if path:
            self.music_path.setText(path); self.save_music()

    def clear_music(self):
        self.music_path.clear(); self.save_music()

    def choose_file(self):
        """Selecciona un destino nuevo y agrega la extensión MP4 si falta."""
        folder = project_dir(self.project_id)
        default = str(folder / 'videos-terminados' / 'tutorial.mp4') if folder else 'tutorial.mp4'
        path, _ = QFileDialog.getSaveFileName(self, 'Guardar video final', default, 'Video MP4 (*.mp4)')
        if path: self.destination.setText(path if Path(path).suffix else path + '.mp4')
    def start_preview(self) -> None:
        """Prepara una copia temporal con las opciones actuales para revisarla."""
        self.preview_count += 1
        self.start(preview=True)

    def start(self, preview: bool = False):
        """Inicia el proceso sin bloquear la interfaz, tras revisar datos visibles."""
        if self.process: return
        path = str(Path(self.preview_dir.name) / f'vista-{self.preview_count}.mp4') if preview else self.destination.text().strip(); source = self.row['source']; voice = self.narration.get('path', '')
        if not path or not source or not voice: QMessageBox.warning(self, 'Faltan datos', 'Seleccioná un destino, importá un video y asociá una locución.'); return
        if Path(path).exists(): QMessageBox.warning(self, 'Destino existente', 'Elegí un archivo que todavía no exista.'); return
        if self.narration.get('script_hash') and self.narration['script_hash'] != script_hash(self.row['script']):
            if QMessageBox.question(self, 'Libreto modificado', 'El libreto cambió desde que se generó la locución. ¿Exportar igualmente?') != QMessageBox.StandardButton.Yes: return
        job = {'source': source, 'voice': voice, 'output': path, 'start': self.timeline.get('start', 0), 'end': self.timeline.get('end', self.duration), 'offset': self.timeline.get('offset', 0), 'cues': self.timeline.get('cues', []), 'cuts': self.timeline.get('cuts', []), 'annotations': self.timeline.get('annotations', []), 'subtitle_mode': self.subtitles.currentData(), 'resolution': self.resolution.currentData(), 'crf': self.quality.currentData(), 'fps': self.fps.currentData()}
        presentation = json.loads(self.row['presentation'])
        presentation.update({'intro_enabled': self.intro_enabled.isChecked(), 'intro_text': self.intro_text.text(), 'intro_duration': self.intro_duration.value(), 'outro_enabled': self.outro_enabled.isChecked(), 'outro_text': self.outro_text.text(), 'outro_duration': self.outro_duration.value()})
        presentation['card_activation_version'] = 1
        presentation.update(card_background=self.card_background.text(), card_text_background=self.card_text_background.text())
        presentation.update({'music_path': self.music_path.text(), 'music_volume': self.music_volume.value(), 'music_fade': self.music_fade.value()})
        if self.music_path.text():
            job['music'] = self.music_path.text(); job['music_volume'] = self.music_volume.value(); job['music_fade'] = self.music_fade.value()
        presentation.update({'subtitle_font': self.subtitle_font.currentText(), 'subtitle_size': self.subtitle_size.value(), 'subtitle_color': self.subtitle_color.currentData(), 'subtitle_position': self.subtitle_position.currentData(), 'subtitle_background': self.subtitle_background.currentData()})
        job['subtitle_style'] = {'font': presentation['subtitle_font'], 'size': presentation['subtitle_size'], 'color': presentation['subtitle_color'], 'position': presentation['subtitle_position'], 'background': presentation['subtitle_background']}
        for key, label in (('intro', 'Introducción'), ('outro', 'Cierre')):
            for kind, field in self.card_media[key].items(): presentation[f'{key}_{kind}'] = field.text()
            if presentation[f'{key}_enabled']:
                text = presentation[f'{key}_text']
                image = presentation[f'{key}_image']; video = presentation[f'{key}_video']
                if not text.strip() and not image and not video:
                    QMessageBox.warning(self, label, 'Indicá texto, una imagen o un video.'); return
                job[key] = {'text': text, 'duration': presentation[f'{key}_duration'], 'image': image, 'video': video, 'background': presentation['card_background'], 'text_background': presentation['card_text_background']}
        job['extend_last_frame'] = self.extend_frame.isChecked()
        if self.watermark.isChecked() and self.profile:
            job['watermark'] = {key: self.profile[key] for key in ('logo', 'position', 'size', 'opacity')}
        files = [('Video original', source), ('Locución', voice)]
        if job.get('music'):
            files.append(('Música', job['music']))
        for section, label in (('intro', 'Introducción'), ('outro', 'Cierre')):
            for kind, name in (('image', 'imagen'), ('video', 'video')):
                media = job.get(section, {}).get(kind)
                if media:
                    files.append((f'{label} · {name}', media))
        if job.get('watermark'):
            files.append(('Logo', job['watermark']['logo']))
        missing = [(label, filename) for label, filename in files if not Path(filename).is_file()]
        if missing:
            details = '\n'.join(f'{label}: {filename}' for label, filename in missing)
            QMessageBox.warning(self, 'Archivos no encontrados', f'No se puede exportar. Revisá o volvé a seleccionar estos archivos:\n\n{details}')
            return
        try: self.store.update(self.project_id, presentation=presentation)
        except Exception as exc: QMessageBox.warning(self, 'Error al guardar', str(exc)); return
        self.result = None; self.error = None; self.cancelling = False; self.buffer = b''; self.job = job; self.last_path = ''; self.preview_mode = preview
        self.progress.setValue(0); self.message.setText('Preparando vista previa…' if preview else 'Preparando exportación…'); self.summary.clear(); self.start_btn.setEnabled(False); self.preview_btn.setEnabled(False); self.cancel_btn.setEnabled(True); self.play_btn.setEnabled(False); self.folder_btn.setEnabled(False)
        self.process = QProcess(self); self.process.setWorkingDirectory(str(Path(__file__).resolve().parents[2])); self.process.started.connect(self.send_job); self.process.readyReadStandardOutput.connect(self.read_output); self.process.readyReadStandardError.connect(self.read_error); self.process.errorOccurred.connect(self.process_error); self.process.finished.connect(self.process_finished); program, args = worker_command('export'); self.process.start(program, args)
    @Slot()
    def send_job(self):
        self.process.write(json.dumps(self.job, ensure_ascii=False).encode('utf-8')); self.process.closeWriteChannel()
    @Slot()
    def read_output(self):
        self.buffer += bytes(self.process.readAllStandardOutput()); prefix = b'PROGRAMAYA_EXPORT:'
        while b'\n' in self.buffer:
            line, self.buffer = self.buffer.split(b'\n', 1)
            if not line.startswith(prefix): continue
            try:
                event = json.loads(line[len(prefix):]); kind, value = event['type'], event['value']
                if kind == 'progress': self.progress.setValue(round(value)); self.message.setText('Preparando vista previa…' if self.preview_mode else 'Exportando video…')
                elif kind == 'result': self.result = value
                elif kind == 'error': self.error = value
            except (ValueError, KeyError, TypeError): self.error = 'Respuesta de exportación inválida.'
    @Slot()
    def read_error(self): self.process.readAllStandardError()
    @Slot(QProcess.ProcessError)
    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart: self.error = 'No se pudo iniciar la exportación.'; self.process_finished(-1, QProcess.ExitStatus.CrashExit)
    @Slot(int, QProcess.ExitStatus)
    def process_finished(self, code, status):
        if not self.process: return
        self.read_output(); self.read_error()
        if self.result and code == 0:
            self.last_path = self.result['path']; self.progress.setValue(100); self.message.setText('Exportación terminada.')
            r = self.result; self.summary.setText(f"{Path(r['path']).name} · {r['duration']:.2f} s · {r['size']/1048576:.2f} MB · {r['width']} × {r['height']} · procesamiento {r['elapsed']:.1f} s")
            if self.preview_mode:
                self.message.setText('Vista previa lista. Es un archivo temporal que se elimina al finalizar la aplicación.')
                self.play_btn.setEnabled(True)
                self.open_video()
            else:
                try: self.store.update(self.project_id, status='Exportado', export_result=r)
                except Exception as exc: QMessageBox.warning(self, 'Archivo creado', f'Se creó el video, pero no se pudo guardar el estado: {exc}')
                self.play_btn.setEnabled(True); self.folder_btn.setEnabled(True)
        elif self.cancelling: self.message.setText('Exportación cancelada; no se publicó el archivo.')
        else: self.message.setText('No se pudo exportar.'); QMessageBox.warning(self, 'Error de exportación', self.error or 'FFmpeg terminó inesperadamente.')
        self.process.deleteLater(); self.process = None; self.start_btn.setEnabled(True); self.preview_btn.setEnabled(True); self.cancel_btn.setEnabled(False)
    def cancel(self):
        """Solicita al proceso detener FFmpeg y limpiar el archivo temporal."""
        if self.process: self.cancelling = True; self.cancel_btn.setEnabled(False); self.message.setText('Cancelando y limpiando archivos temporales…'); self.process.terminate()
    def open_video(self):
        if self.last_path and not QDesktopServices.openUrl(QUrl.fromLocalFile(self.last_path)):
            QMessageBox.warning(self, 'No se pudo abrir el video', 'No se pudo abrir el reproductor del sistema. Revisá la asociación de archivos MP4 e intentá nuevamente.')
    def open_folder(self):
        if self.last_path: QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.last_path).parent)))
    def reject(self):
        if self.process: QMessageBox.information(self, 'Exportación en curso', 'Cancelá y esperá a que termine la exportación antes de cerrar.'); return
        super().reject()
    def closeEvent(self, event):
        if self.process: QMessageBox.information(self, 'Exportación en curso', 'Cancelá y esperá a que termine la exportación antes de cerrar.'); event.ignore()
        else: event.accept()
