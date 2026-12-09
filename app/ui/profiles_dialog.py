"""Perfiles reutilizables de identidad visual para aplicaciones."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QSpinBox, QVBoxLayout)
from app.store import Store


class ProfilesDialog(QDialog):
    """Gestiona perfiles y permite asignarlos al proyecto seleccionado."""
    def __init__(self, store: Store, project_id: int | None, parent=None):
        super().__init__(parent); self.store = store; self.project_id = project_id; self.rows = []; self.selected_id = None
        self.setWindowTitle('Perfiles de aplicaciones'); self.resize(700, 600); layout = QVBoxLayout(self)
        note = QLabel('Los perfiles guardan la ubicación del logo y opciones de marca de agua. El archivo de imagen permanece en su ubicación original.'); note.setWordWrap(True); layout.addWidget(note)
        self.list = QListWidget(); self.list.currentRowChanged.connect(self.select); layout.addWidget(self.list)
        form = QFormLayout(); layout.addLayout(form)
        self.name = QLineEdit(); form.addRow('Nombre:', self.name)
        self.logo = QLineEdit(); browse = QPushButton('Elegir imagen…'); browse.clicked.connect(self.choose_logo); logo_row = QHBoxLayout(); logo_row.addWidget(self.logo); logo_row.addWidget(browse); form.addRow('Logo:', logo_row)
        self.position = QComboBox()
        for title, value in [('Abajo a la derecha', 'bottom_right'), ('Abajo a la izquierda', 'bottom_left'), ('Arriba a la derecha', 'top_right'), ('Arriba a la izquierda', 'top_left')]: self.position.addItem(title, value)
        form.addRow('Posición:', self.position)
        self.size = QSpinBox(); self.size.setRange(5, 40); self.size.setSuffix(' % del ancho'); self.size.setValue(20); form.addRow('Tamaño máximo:', self.size)
        self.opacity = QSpinBox(); self.opacity.setRange(10, 100); self.opacity.setValue(80); self.opacity.setSuffix(' %'); form.addRow('Opacidad:', self.opacity)
        buttons = QHBoxLayout(); layout.addLayout(buttons)
        for text, fn in [('Nuevo', self.new), ('Guardar', self.save), ('Asignar al proyecto', self.assign), ('Eliminar perfil', self.delete)]:
            button = QPushButton(text); button.clicked.connect(fn); buttons.addWidget(button)
        self.refresh()
    def refresh(self, selected=None):
        self.rows = self.store.list_profiles(); self.list.blockSignals(True); self.list.clear()
        for row in self.rows: self.list.addItem(row['name'])
        self.list.blockSignals(False); index = next((i for i, row in enumerate(self.rows) if row['id'] == selected), -1); self.list.setCurrentRow(index)
        if index < 0: self.new()
    def new(self):
        self.list.blockSignals(True); self.list.clearSelection(); self.list.setCurrentRow(-1); self.list.blockSignals(False)
        self.selected_id = None; self.name.clear(); self.logo.clear(); self.position.setCurrentIndex(0); self.size.setValue(20); self.opacity.setValue(80)
    def select(self, index):
        if not 0 <= index < len(self.rows): return
        row = self.rows[index]; self.selected_id = row['id']; self.name.setText(row['name']); self.logo.setText(row['logo']); self.position.setCurrentIndex(self.position.findData(row['position'])); self.size.setValue(row['size']); self.opacity.setValue(row['opacity'])
    def choose_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Seleccionar logo', '', 'Imágenes (*.png *.jpg *.jpeg *.webp)')
        if path: self.logo.setText(path)
    def save(self):
        """Valida la imagen local y guarda la configuración sin copiarla."""
        path = self.logo.text().strip()
        if path and (not Path(path).is_file() or not QImageReader(path).canRead()): QMessageBox.warning(self, 'Logo inválido', 'Elegí una imagen existente que pueda leerse.'); return
        try:
            ident = self.store.save_profile(self.selected_id, self.name.text(), str(Path(path).resolve()) if path else '', self.position.currentData(), self.size.value(), self.opacity.value()); self.refresh(ident)
        except (ValueError, sqlite3.Error) as exc: QMessageBox.warning(self, 'No se pudo guardar', str(exc))
    def assign(self):
        """Asocia al proyecto el perfil guardado, sin modificar los medios."""
        if self.project_id is None: QMessageBox.information(self, 'Asignar perfil', 'Seleccioná primero un proyecto en la ventana principal.'); return
        if self.selected_id is None: QMessageBox.information(self, 'Asignar perfil', 'Guardá y seleccioná primero un perfil.'); return
        selected = next(row for row in self.rows if row['id'] == self.selected_id)
        self.store.update(self.project_id, application=selected['name']); QMessageBox.information(self, 'Perfil asignado', f"Perfil asignado: {selected['name']}")
    def delete(self):
        """Elimina solo el registro tras confirmación; no elimina imágenes."""
        if self.selected_id is None: return
        if QMessageBox.question(self, 'Eliminar perfil', '¿Eliminar este perfil? Los proyectos conservarán el nombre y el archivo de imagen no se eliminará.') == QMessageBox.StandardButton.Yes:
            self.store.delete_profile(self.selected_id); self.refresh()
