"""Comparación y aplicación explícita de propuestas de proveedores de texto."""
from __future__ import annotations
import re
from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QTextEdit, QVBoxLayout
from app.services.ai.providers import INSTRUCTION, OllamaProvider, OpenAIProvider

MARKERS = re.compile(r'\[(?:ESCENA|PAUSA):[^\]]*\]', re.IGNORECASE)


class RequestWorker(QObject):
    """Consulta un proveedor en segundo plano sin acceder a widgets ni SQLite."""
    done = Signal(str)
    failed = Signal(str)
    def __init__(self, provider, text: str): super().__init__(); self.provider = provider; self.text = text
    @Slot()
    def run(self):
        try: self.done.emit(self.provider.improve(self.text))
        except Exception as exc: self.failed.emit(str(exc))


class AiDialog(QDialog):
    """Permite copiar un prompt o revisar una propuesta antes de aplicarla."""
    def __init__(self, text: str, parent=None):
        super().__init__(parent); self.original = text; self.thread = None; self.accepted_text = None
        self.setWindowTitle('Mejorar libreto'); self.resize(750, 600)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Revisá la propuesta: la IA puede cometer errores o inventar información.'))
        form = QFormLayout(); layout.addLayout(form)
        self.provider = QComboBox(); self.provider.addItems(['Manual / copiar a ChatGPT', 'Ollama local', 'OpenAI API']); form.addRow('Proveedor:', self.provider)
        self.model = QLineEdit(); self.model.setPlaceholderText('Nombre del modelo instalado o habilitado'); form.addRow('Modelo:', self.model)
        self.key = QLineEdit(); self.key.setEchoMode(QLineEdit.EchoMode.Password); self.key.setPlaceholderText('Solo para esta solicitud; no se guarda'); form.addRow('Clave API:', self.key)
        self.description = QLabel(); self.description.setWordWrap(True); layout.addWidget(self.description)
        self.provider.currentIndexChanged.connect(self.update_options)
        actions = QHBoxLayout(); layout.addLayout(actions)
        self.run_button = QPushButton('Copiar instrucciones y libreto'); self.run_button.clicked.connect(self.run); actions.addWidget(self.run_button)
        self.progress = QProgressBar(); self.progress.setRange(0, 0); self.progress.hide(); actions.addWidget(self.progress)
        layout.addWidget(QLabel('Propuesta: pegá aquí la respuesta manual o revisá la respuesta recibida.'))
        self.output = QTextEdit(); layout.addWidget(self.output)
        apply = QPushButton('Aplicar propuesta al libreto'); apply.clicked.connect(self.apply); layout.addWidget(apply)
        self.update_options()

    def update_options(self):
        """Muestra requisitos y costos de la opción seleccionada."""
        index = self.provider.currentIndex(); self.model.setEnabled(index != 0); self.key.setEnabled(index == 2)
        self.run_button.setText('Copiar instrucciones y libreto' if index == 0 else 'Solicitar propuesta')
        self.description.setText(['Copiá el texto, usá el servicio que prefieras y pegá aquí el resultado. La aplicación no envía datos.', 'Requiere Ollama activo y un modelo local ya instalado. El texto se envía al servidor de este equipo; revisá que el modelo elegido no use servicios en la nube.', 'Envía el libreto a OpenAI por Internet y puede generar costos. ChatGPT Plus no incluye necesariamente acceso a la API.'][index])

    def run(self):
        """Pide consentimiento antes de cualquier envío y consulta en otro hilo."""
        index = self.provider.currentIndex()
        if index == 0:
            QApplication.clipboard().setText(INSTRUCTION + self.original); self.description.setText('Instrucciones y libreto copiados. Pegá el resultado en el panel inferior.'); return
        model = self.model.text().strip(); key = self.key.text().strip()
        if not model or (index == 2 and not key): QMessageBox.warning(self, 'Datos faltantes', 'Indicá el modelo y, para OpenAI, la clave API.'); return
        target = 'Ollama en este equipo' if index == 1 else 'OpenAI por Internet; puede generar costos'
        if QMessageBox.question(self, 'Confirmar envío', f'Se enviará el libreto completo a {target}. ¿Continuar?') != QMessageBox.StandardButton.Yes: return
        provider = OllamaProvider(model) if index == 1 else OpenAIProvider(model, key)
        self.thread = QThread(self); self.worker = RequestWorker(provider, self.original); self.worker.moveToThread(self.thread); self.thread.started.connect(self.worker.run)
        self.worker.done.connect(self.show_result); self.worker.failed.connect(self.show_error)
        self.worker.done.connect(self.thread.quit); self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater); self.thread.finished.connect(self.thread.deleteLater); self.thread.finished.connect(self.thread_finished)
        self.run_button.setEnabled(False); self.provider.setEnabled(False); self.progress.show(); self.thread.start()

    @Slot(str)
    def show_result(self, result):
        self.output.setPlainText(result); self.description.setText('Revisá la propuesta antes de aplicarla; no se modificó el libreto.')
    @Slot(str)
    def show_error(self, message): QMessageBox.warning(self, 'Error del proveedor', message)
    @Slot()
    def thread_finished(self): self.thread = None; self.run_button.setEnabled(True); self.provider.setEnabled(True); self.progress.hide(); self.key.clear()
    def apply(self):
        """Exige texto y confirma si faltan o cambiaron marcas estructurales."""
        if self.thread:
            QMessageBox.information(self, 'Consulta en curso', 'Esperá a que termine la consulta antes de aplicar.'); return
        result = self.output.toPlainText().strip()
        if not result: QMessageBox.warning(self, 'Sin propuesta', 'Pegá o generá una propuesta primero.'); return
        if MARKERS.findall(result) != MARKERS.findall(self.original):
            QMessageBox.warning(self, 'Marcas modificadas', 'La propuesta cambió las marcas de escenas o pausas. Restituilas antes de aplicar.'); return
        self.accepted_text = result; self.accept()
    def reject(self):
        if self.thread: QMessageBox.information(self, 'Consulta en curso', 'Esperá a que termine la consulta antes de cerrar.'); return
        super().reject()
    def closeEvent(self, event):
        if self.thread: QMessageBox.information(self, 'Consulta en curso', 'Esperá a que termine la consulta antes de cerrar.'); event.ignore()
        else: event.accept()
