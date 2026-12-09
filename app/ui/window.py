"""Ventana de gestión y reproducción de la primera etapa."""
from __future__ import annotations
import json
import os
import logging
from datetime import datetime
from pathlib import Path
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QObject, QThread, QUrl, Qt, Signal, Slot
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QDialog, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QMainWindow, QMessageBox, QPushButton, QScrollArea, QSlider, QSplitter, QTabWidget, QTextEdit, QVBoxLayout, QWidget)
from app.services.media import probe, separate
from app.services.recovery.backups import backup_database, list_projects
from app.services.diagnostics.checks import report
from app.store import Store, data_dir, project_dir
from app.ui.script_dialog import ScriptDialog
from app.ui.voice_dialog import VoiceDialog
from app.ui.timeline_dialog import TimelineDialog
from app.ui.export_dialog import ExportDialog
from app.ui.profiles_dialog import ProfilesDialog


class Worker(QObject):
    """Ejecuta una función fuera del hilo gráfico y comunica su resultado."""
    done = Signal(object)
    failed = Signal(str)
    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
    def run(self):
        try:
            self.done.emit(self.fn(*self.args))
        except Exception as exc:
            logging.exception('Falló la operación multimedia')
            self.failed.emit(str(exc))


class Window(QMainWindow):
    """Proyectos, importación, controles de reproducción y extracción."""
    def __init__(self):
        super().__init__()
        self.store = Store()
        self.row = None
        self.thread = None
        self.task_callback = None
        self.setWindowTitle('ProgramaYa Studio')
        self.resize(1100, 700)
        self.setAcceptDrops(True)
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #f3f6fc; color: #233254; font-size: 18px; }
            QLabel#brand { color: #273b78; font-size: 24px; font-weight: 800; padding: 8px; }
            QLabel#notice { color: #526786; padding: 4px 8px; }
            QPushButton { background: #e2eafb; border: 1px solid #c8d6f3; border-radius: 7px; padding: 8px 12px; color: #273f79; }
            QPushButton:hover { background: #ccdbfa; border-color: #9fb9ef; }
            QPushButton:pressed { background: #aec7f5; }
            QPushButton:disabled { color: #98a6ba; background: #edf0f5; border-color: #e3e8f0; }
            QListWidget, QTextEdit, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTableWidget { background: white; border: 1px solid #d0dbed; border-radius: 6px; padding: 3px; selection-background-color: #607fe1; }
            QTabWidget::pane { border: 1px solid #d4def0; border-radius: 8px; background: #f9fbff; }
            QTabBar::tab { background: #dce5f7; color: #405987; padding: 11px 14px; margin-right: 4px; border-top-left-radius: 7px; border-top-right-radius: 7px; }
            QTabBar::tab:selected { background: #526fd0; color: white; font-weight: bold; }
            QTabBar::tab:hover:!selected { background: #c5d6f6; }
            QProgressBar { border: 1px solid #cedaf0; border-radius: 5px; text-align: center; background: white; }
            QProgressBar::chunk { background: #50b9a6; border-radius: 4px; }
        """)
        root = QWidget(); self.setCentralWidget(root); outer = QVBoxLayout(root)
        title = QLabel('✦  ProgramaYa Studio'); title.setObjectName('brand'); outer.addWidget(title)
        self.notice = QLabel('Creá o seleccioná un proyecto y recorré las etapas para crear tu video.'); self.notice.setObjectName('notice'); outer.addWidget(self.notice)
        split = QSplitter(); outer.addWidget(split, 1)
        left = QWidget(); ll = QVBoxLayout(left); split.addWidget(left)
        label = QLabel('TUS PROYECTOS'); label.setStyleSheet('font-weight: bold; color: #60729a; padding: 5px'); ll.addWidget(label)
        self.projects = QListWidget(); self.projects.currentRowChanged.connect(self.select); ll.addWidget(self.projects, 1)
        for label, fn in [('Nuevo', self.new), ('Renombrar', self.rename), ('Duplicar', self.duplicate), ('Eliminar', self.delete), ('Perfiles de aplicaciones', self.open_profiles), ('Crear copia de seguridad', self.create_backup), ('Recuperar proyecto', self.recover_backup), ('Diagnóstico', self.diagnostics), ('Registros', self.logs)]:
            b = QPushButton(label); b.clicked.connect(fn); ll.addWidget(b)
        right = QWidget(); rr = QVBoxLayout(right); split.addWidget(right); split.setSizes([235, 1000])
        self.heading = QLabel('Seleccioná o creá un proyecto'); self.heading.setStyleSheet('font-size: 18px; font-weight: bold; color: #273b78; padding: 5px'); rr.addWidget(self.heading)
        self.tabs = QTabWidget(); self.tabs.setDocumentMode(True); rr.addWidget(self.tabs, 1)
        self.active_page = None; self.active_index = 0
        imported = QWidget(); imported_layout = QVBoxLayout(imported)
        intro = QLabel('1  ·  Importá tu grabación y comprobá que se vea y se escuche.'); intro.setWordWrap(True); imported_layout.addWidget(intro)
        self.video = QVideoWidget(); self.video.setMinimumHeight(200); imported_layout.addWidget(self.video, 1)
        self.player = QMediaPlayer(self); self.audio = QAudioOutput(self); self.player.setAudioOutput(self.audio); self.player.setVideoOutput(self.video)
        controls = QHBoxLayout(); imported_layout.addLayout(controls)
        play = QPushButton('▶ / ⏸'); play.clicked.connect(self.toggle); controls.addWidget(play)
        self.seek = QSlider(Qt.Orientation.Horizontal); self.seek.sliderMoved.connect(self.player.setPosition); controls.addWidget(self.seek, 1)
        self.clock = QLabel('0:00 / 0:00'); controls.addWidget(self.clock)
        volume = QSlider(Qt.Orientation.Horizontal); volume.setRange(0,100); volume.setValue(70); volume.setMaximumWidth(100); volume.valueChanged.connect(lambda v: self.audio.setVolume(v/100)); controls.addWidget(QLabel('Volumen')); controls.addWidget(volume); self.audio.setVolume(.7)
        self.player.durationChanged.connect(self.duration); self.player.positionChanged.connect(self.position)
        self.player.errorOccurred.connect(lambda error, text: self.error(text) if text else None)
        choose = QPushButton('Importar video…'); choose.clicked.connect(self.import_video); imported_layout.addWidget(choose)
        self.folder_button = QPushButton('Abrir carpeta del proyecto'); self.folder_button.clicked.connect(self.open_project_folder); self.folder_button.setVisible(bool(os.environ.get('PROGRAMAYA_PROJECTS_DIR'))); imported_layout.addWidget(self.folder_button)
        self.info = QTextEdit(); self.info.setReadOnly(True); self.info.setMaximumHeight(145); imported_layout.addWidget(self.info)
        self.tabs.addTab(imported, '1  Importar')
        separate_page = QWidget(); separate_layout = QVBoxLayout(separate_page)
        separate_title = QLabel('2  ·  Separar audio y video'); separate_title.setStyleSheet('font-size: 19px; font-weight: bold; color: #273b78'); separate_layout.addWidget(separate_title)
        separate_note = QLabel('Este paso es opcional. Podés guardar el audio en WAV o una copia del video sin sonido. La transcripción también puede usar el video original directamente.'); separate_note.setWordWrap(True); separate_layout.addWidget(separate_note)
        for label, audio_only in [('Guardar audio WAV…', True), ('Guardar video sin audio…', False)]:
            button = QPushButton(label); button.clicked.connect(lambda checked=False, audio=audio_only: self.extract(audio)); separate_layout.addWidget(button)
        separate_layout.addStretch(); self.tabs.addTab(separate_page, '2  Separar audio')
        for label in ('3  Libreto', '4  Locución', '5  Edición y subtítulos', '6  Exportar'):
            self.tabs.addTab(QWidget(), label)
        self.tabs.currentChanged.connect(self.change_step)
        self.refresh()

    def close_active_page(self):
        """Guarda la etapa abierta y evita abandonar trabajos en curso."""
        if self.active_page is None:
            return True
        page = self.active_page
        container = self.tabs.widget(self.active_index)
        if not page.close():
            return False
        self.tabs.removeTab(self.active_index)
        self.tabs.insertTab(self.active_index, QWidget(), self.step_label(self.active_index))
        container.deleteLater(); self.active_page = None
        return True

    @staticmethod
    def step_label(index):
        return ('1  Importar', '2  Separar audio', '3  Libreto', '4  Locución', '5  Edición y subtítulos', '6  Exportar')[index]

    def change_step(self, index):
        """Abre la etapa en la pestaña y recarga los datos guardados del proyecto."""
        if index < 0 or index == self.active_index:
            return
        self.tabs.blockSignals(True)
        if not self.close_active_page():
            self.tabs.setCurrentIndex(self.active_index); self.tabs.blockSignals(False); return
        self.player.stop()
        self.active_index = index
        if self.row:
            self.row = self.store.get(self.row['id'])
        if index >= 2 and self.row and (index != 4 or self.row['source']):
            cls = (ScriptDialog, VoiceDialog, TimelineDialog, ExportDialog)[index - 2]
            page = cls(self.store, self.row['id'], self.tabs)
            page.setWindowFlags(Qt.WindowType.Widget)
            container = page
            if index == 4:
                container = QScrollArea(); container.setWidgetResizable(True); container.setWidget(page)
            self.tabs.removeTab(index); self.tabs.insertTab(index, container, self.step_label(index))
            self.active_page = page
        elif index >= 2:
            page = QWidget(); layout = QVBoxLayout(page)
            message = 'Importá primero un video en la etapa 1.' if self.row else 'Creá o seleccioná un proyecto para continuar.'
            label = QLabel(message); label.setWordWrap(True); layout.addWidget(label); layout.addStretch()
            self.tabs.removeTab(index); self.tabs.insertTab(index, page, self.step_label(index))
        self.tabs.setCurrentIndex(index); self.tabs.blockSignals(False)

    def refresh(self, selected=None):
        self.rows = self.store.list(); self.projects.blockSignals(True); self.projects.clear()
        for row in self.rows:
            self.projects.addItem(f"{row['name']}\n{row['application'] or 'Sin aplicación'} · {row['status']} · {row['modified']}")
        self.projects.blockSignals(False)
        index = next((i for i, row in enumerate(self.rows) if row['id'] == selected), -1)
        self.projects.setCurrentRow(index)
        if index < 0: self.select(-1)

    def select(self, index):
        next_row = self.rows[index] if 0 <= index < len(self.rows) else None
        if (self.row['id'] if self.row else None) != (next_row['id'] if next_row else None):
            self.tabs.blockSignals(True)
            if not self.close_active_page():
                old = next((i for i, item in enumerate(self.rows) if self.row and item['id'] == self.row['id']), -1)
                self.projects.blockSignals(True); self.projects.setCurrentRow(old); self.projects.blockSignals(False)
                self.tabs.blockSignals(False); return
            self.active_index = 0; self.tabs.setCurrentIndex(0); self.tabs.blockSignals(False)
        self.player.stop(); self.row = next_row
        if not self.row:
            self.heading.setText('Seleccioná o creá un proyecto'); self.info.clear(); self.player.setSource(QUrl()); return
        self.heading.setText(self.row['name']); source = self.row['source']
        self.player.setSource(QUrl.fromLocalFile(source) if source else QUrl())
        if source:
            info = json.loads(self.row['metadata']); streams = info.get('streams', []); video = next((s for s in streams if s.get('codec_type') == 'video'), {}); audios = [s for s in streams if s.get('codec_type') == 'audio']; fmt = info.get('format', {})
            self.info.setPlainText(f"Archivo: {source}\nTamaño: {int(fmt.get('size', 0))/1048576:.2f} MB · Duración: {float(fmt.get('duration', 0)):.2f} s\nResolución: {video.get('width', '?')} × {video.get('height', '?')} · FPS: {video.get('avg_frame_rate', '?')} · Video: {video.get('codec_name', '?')}\nAudio: {', '.join(a.get('codec_name', '?') for a in audios) or 'sin audio'} · Pistas: {len(audios)}\nImportación: {info.get('imported_at', '—')}")
        else: self.info.setPlainText('Importá o arrastrá un video para comenzar.')

    def leave_project(self):
        """Vuelve al inicio antes de cambiar o eliminar el proyecto activo."""
        self.tabs.setCurrentIndex(0)
        return self.tabs.currentIndex() == 0

    def new(self):
        if not self.leave_project(): return
        name, ok = QInputDialog.getText(self, 'Nuevo proyecto', 'Nombre:')
        if not ok or not name.strip(): return
        application, ok = QInputDialog.getText(self, 'Nuevo proyecto', 'Aplicación asociada (opcional):')
        if ok: self.refresh(self.store.create(name.strip(), application.strip()))
    def rename(self):
        if not self.row: return
        name, ok = QInputDialog.getText(self, 'Renombrar', 'Nombre:', text=self.row['name'])
        if ok and name.strip(): self.store.update(self.row['id'], name=name.strip()); self.refresh(self.row['id'])
    def duplicate(self):
        if self.row: self.refresh(self.store.duplicate(self.row))
    def delete(self):
        if not self.leave_project(): return
        if self.row and QMessageBox.question(self, 'Eliminar proyecto', '¿Eliminar este proyecto? Los archivos originales no se borrarán.') == QMessageBox.StandardButton.Yes:
            self.store.delete(self.row['id']); self.refresh()
    def open_profiles(self):
        """Administra perfiles y permite asignar uno al proyecto seleccionado."""
        ident = self.row['id'] if self.row else None
        ProfilesDialog(self.store, ident, self).exec(); self.refresh(ident)
    def create_backup(self):
        """Crea una copia coherente sin sobrescribir archivos existentes."""
        path, _ = QFileDialog.getSaveFileName(self, 'Crear copia de seguridad', 'programaya-copia.sqlite3', 'Copia SQLite (*.sqlite3)')
        if path:
            destination = Path(path if Path(path).suffix else path + '.sqlite3')
            self.run_task(backup_database, (self.store.path, destination), lambda result: QMessageBox.information(self, 'Copia creada', f'La copia se guardó en:\n{result}\n\nLos videos y audios no están incluidos.'))

    def daily_backup(self):
        """Inicia una copia diaria al abrir; nunca elimina copias anteriores."""
        try:
            directory = data_dir() / 'backups'; directory.mkdir(parents=True, exist_ok=True)
            target = directory / f"programaya-{datetime.now().astimezone().date().isoformat()}.sqlite3"
            if not target.exists(): self.run_task(backup_database, (self.store.path, target), lambda _: None)
        except OSError as exc:
            logging.warning('No se pudo preparar la copia diaria: %s', exc)
            self.notice.setText('No se pudo crear la copia diaria. Revisá el espacio y los permisos.')

    def recover_backup(self):
        """Inspecciona una copia; recuperar crea otro proyecto, no reemplaza datos."""
        path, _ = QFileDialog.getOpenFileName(self, 'Seleccionar copia de seguridad', str(data_dir() / 'backups'), 'Copia SQLite (*.sqlite3 *.db);;Todos los archivos (*)')
        if not path: return
        if Path(path).resolve() == self.store.path: self.error('Elegí una copia de seguridad, no la base activa.'); return
        self.run_task(list_projects, (Path(path),), self.choose_recovery)

    def choose_recovery(self, projects):
        """Selecciona el proyecto recuperado y advierte que los medios son externos."""
        if not projects: QMessageBox.information(self, 'Recuperar proyecto', 'La copia no contiene proyectos.'); return
        labels = [f"{item['name']} (ID {item['id']})" for item in projects]
        label, ok = QInputDialog.getItem(self, 'Recuperar proyecto', 'Elegí un proyecto de la copia:', labels, 0, False)
        if not ok: return
        item = projects[labels.index(label)]
        if QMessageBox.question(self, 'Recuperar proyecto', 'Se creará otro proyecto sin reemplazar los existentes. Los videos y audios siguen en sus ubicaciones originales. ¿Continuar?') != QMessageBox.StandardButton.Yes: return
        ident = self.store.recover(item); self.refresh(ident)
        missing = []
        if item['source'] and not Path(item['source']).is_file(): missing.append('video')
        narration_path = json.loads(item['narration']).get('path', '')
        if narration_path and not Path(narration_path).is_file(): missing.append('locución')
        suffix = (' No se encuentran estos archivos referenciados: ' + ', '.join(missing) + '.') if missing else ''
        QMessageBox.information(self, 'Proyecto recuperado', 'Se creó una copia del proyecto.' + suffix)

    def diagnostics(self):
        """Ejecuta las comprobaciones locales en segundo plano."""
        def show(result):
            dialog = QDialog(self); dialog.setWindowTitle('Diagnóstico'); dialog.resize(750, 500); layout = QVBoxLayout(dialog); view = QTextEdit(); view.setReadOnly(True); view.setPlainText(result); layout.addWidget(view); dialog.exec()
        self.run_task(report, (data_dir(),), show)

    def logs(self):
        dialog = QDialog(self); dialog.setWindowTitle('Registros de diagnóstico'); dialog.resize(800,500); layout = QVBoxLayout(dialog); view = QTextEdit(); view.setReadOnly(True); p = data_dir() / 'studio.log'; view.setPlainText(p.read_text(errors='replace') if p.exists() else 'Sin registros.'); layout.addWidget(view); dialog.exec()
    def error(self, message): QMessageBox.warning(self, 'ProgramaYa Studio', message)
    def run_task(self, fn, args, callback):
        """Inicia el trabajo y entrega su resultado en el hilo de la ventana."""
        if self.thread: self.error('Ya hay una operación en curso.'); return
        self.task_callback = callback
        self.notice.setText('Procesando archivo…')
        self.thread = QThread(self); self.worker = Worker(fn, *args); self.worker.moveToThread(self.thread); self.thread.started.connect(self.worker.run)
        # Un método Qt de la ventana recibe la señal en el hilo principal; una
        # función local conectada directamente podría ejecutarse en el trabajador.
        self.worker.done.connect(self.task_done, Qt.ConnectionType.QueuedConnection)
        self.worker.failed.connect(self.task_failed, Qt.ConnectionType.QueuedConnection)
        self.worker.done.connect(self.thread.quit); self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater); self.thread.finished.connect(self.thread.deleteLater); self.thread.finished.connect(self.task_finished); self.thread.start()

    @Slot(object)
    def task_done(self, result):
        """Procesa el resultado en el hilo gráfico y comunica errores de guardado."""
        try:
            self.task_callback(result)
            self.notice.setText('Operación completada.')
        except Exception as exc:
            logging.exception('No se pudo aplicar el resultado de la operación')
            self.notice.setText('No se pudo completar la operación.')
            self.error(str(exc))

    @Slot(str)
    def task_failed(self, message):
        """Muestra un error del trabajador sin ocultarlo en la consola."""
        self.notice.setText('No se pudo completar la operación.')
        self.error(message)

    @Slot()
    def task_finished(self):
        """Libera las referencias luego de finalizar el hilo."""
        self.thread = None
        self.task_callback = None
    def open_script(self):
        """Abre el editor del proyecto seleccionado, incluso sin video."""
        if not self.row: self.error('Seleccioná un proyecto.'); return
        ident = self.row['id']
        ScriptDialog(self.store, ident, self).exec()
        self.refresh(ident)
    def open_voice(self):
        """Abre las herramientas de locución del proyecto seleccionado."""
        if not self.row: self.error('Seleccioná un proyecto.'); return
        ident = self.row['id']; self.player.stop()
        VoiceDialog(self.store, ident, self).exec(); self.refresh(ident)
    def open_timeline(self):
        """Abre la vista previa y la edición manual de subtítulos."""
        if not self.row or not self.row['source']: self.error('Importá primero un video.'); return
        ident = self.row['id']; self.player.stop()
        TimelineDialog(self.store, ident, self).exec(); self.refresh(ident)
    def open_export(self):
        """Abre la exportación del proyecto activo."""
        if not self.row: self.error('Seleccioná un proyecto.'); return
        ident = self.row['id']; self.player.stop()
        ExportDialog(self.store, ident, self).exec(); self.refresh(ident)
    def open_project_folder(self):
        """Abre el directorio de materiales del proyecto seleccionado."""
        if not self.row: self.error('Seleccioná un proyecto.'); return
        try:
            folder = project_dir(self.row['id'])
            if folder: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        except OSError as exc: self.error(f'No se pudo abrir la carpeta del proyecto: {exc}')

    def import_video(self):
        if not self.row: self.error('Seleccioná un proyecto.'); return
        folder = project_dir(self.row['id'])
        initial = str(folder / 'materiales') if folder else ''
        path, _ = QFileDialog.getOpenFileName(self, 'Importar video', initial, 'Videos (*.mp4 *.mkv *.webm *.mov *.avi)')
        if path: self.import_path(path)
    def import_path(self, path):
        if not self.row: self.error('Seleccioná un proyecto.'); return
        ident = self.row['id']
        replacing = bool(self.row['source'] and str(Path(path).resolve()) != self.row['source'])
        if replacing and json.loads(self.row['transcript']):
            if QMessageBox.question(self, 'Cambiar video', 'Cambiar el video eliminará la transcripción anterior. El libreto se conservará. ¿Continuar?') != QMessageBox.StandardButton.Yes: return
        def complete(info):
            info['imported_at'] = datetime.now().astimezone().isoformat(timespec='seconds')
            fields = {'source': str(Path(path).resolve()), 'metadata': info, 'status': 'Video importado'}
            if replacing: fields['transcript'] = []
            self.store.update(ident, **fields); self.refresh(ident)
        self.run_task(probe, (Path(path),), complete)
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls(): event.acceptProposedAction()
    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile(): self.import_path(urls[0].toLocalFile())
    def extract(self, audio):
        if not self.row or not self.row['source']: self.error('Importá primero un video.'); return
        source = Path(self.row['source']); folder = project_dir(self.row['id']); default = (folder / ('audio' if audio else 'materiales') / (source.stem + ('-audio.wav' if audio else '-sin-audio.mkv'))) if folder else source.with_name(source.stem + ('-audio.wav' if audio else '-sin-audio.mkv')); dest, _ = QFileDialog.getSaveFileName(self, 'Guardar extracción', str(default), 'WAV (*.wav)' if audio else 'Matroska (*.mkv)')
        if dest: self.run_task(separate, (source, Path(dest), audio), lambda _: QMessageBox.information(self, 'Extracción completa', f'Archivo guardado en:\n{dest}'))
    def toggle(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState: self.player.pause()
        else: self.player.play()
    def duration(self, value): self.seek.setRange(0, value); self.position(self.player.position())
    def position(self, value):
        if not self.seek.isSliderDown(): self.seek.setValue(value)
        def fmt(ms): return f'{ms//60000}:{ms//1000%60:02d}'
        self.clock.setText(f'{fmt(value)} / {fmt(self.player.duration())}')
    def closeEvent(self, event):
        if self.thread: self.error('Esperá a que termine la operación en curso.'); event.ignore()
        else:
            self.tabs.blockSignals(True)
            closed = self.close_active_page()
            self.tabs.blockSignals(False)
            if not closed: event.ignore(); return
            self.store.db.close(); event.accept()
