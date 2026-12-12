"""Localización explícita de medios referenciados que ya no están disponibles."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import (QDialog, QFileDialog, QLabel, QListWidget,
                               QMessageBox, QPushButton, QVBoxLayout)

from app.store import Store


class MissingMediaDialog(QDialog):
    """Permite volver a vincular archivos faltantes sin modificar su contenido."""

    def __init__(self, store: Store, project_id: int, parent=None):
        super().__init__(parent)
        self.store = store
        self.project_id = project_id
        self.setWindowTitle('Archivos faltantes')
        self.resize(750, 420)
        layout = QVBoxLayout(self)
        note = QLabel('Seleccioná un archivo faltante y buscá el mismo archivo en su nueva ubicación. La aplicación no puede comprobar que sea idéntico. Los logos pertenecen al perfil y pueden usarse en otros proyectos.')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.items = QListWidget()
        layout.addWidget(self.items)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        button = QPushButton('Buscar archivo seleccionado…')
        button.clicked.connect(self.relink_selected)
        layout.addWidget(button)
        close = QPushButton('Cerrar')
        close.clicked.connect(self.accept)
        layout.addWidget(close)
        self.refresh()

    def refresh(self) -> None:
        """Enumera únicamente rutas guardadas que no apuntan a archivos accesibles."""
        row = self.store.get(self.project_id)
        narration = json.loads(row['narration'])
        presentation = json.loads(row['presentation'])
        entries = [('source', 'Video original', row['source']),
                   ('narration', 'Locución', narration.get('path', ''))]
        for key, label in (('music_path', 'Música'), ('intro_image', 'Imagen de introducción'),
                           ('intro_video', 'Video de introducción'), ('outro_image', 'Imagen de cierre'),
                           ('outro_video', 'Video de cierre')):
            entries.append((key, label, presentation.get(key, '')))
        profile = self.store.profile_for(row['application']) if row['application'] else None
        if profile:
            entries.append(('logo', 'Logo del perfil', profile['logo']))
        self.missing = [(key, label, path) for key, label, path in entries if path and not Path(path).is_file()]
        self.items.clear()
        for _, label, path in self.missing:
            self.items.addItem(f'{label}: {path}')
        self.status.setText(f'{len(self.missing)} archivo(s) faltante(s).' if self.missing else 'No se encontraron rutas de archivos faltantes.')

    def relink_selected(self) -> None:
        """Solicita el mismo archivo y actualiza solamente la referencia elegida."""
        index = self.items.currentRow()
        if not 0 <= index < len(self.missing):
            self.status.setText('Seleccioná un archivo faltante de la lista.')
            return
        key, label, old_path = self.missing[index]
        path, _ = QFileDialog.getOpenFileName(self, f'Buscar {label}', str(Path(old_path).parent), 'Todos los archivos (*)')
        if not path:
            return
        replacement = Path(path).resolve()
        if not replacement.is_file():
            QMessageBox.warning(self, 'Archivo no encontrado', 'Seleccioná un archivo accesible.')
            return
        extra = ' El logo cambiará también para los demás proyectos que usen este perfil.' if key == 'logo' else ''
        if QMessageBox.question(self, 'Confirmar archivo', f'¿Es el mismo archivo que se usaba antes?\n\n{label}: {replacement}\n\nNo se puede verificar su identidad automáticamente.{extra}') != QMessageBox.StandardButton.Yes:
            return
        try:
            row = self.store.get(self.project_id)
            if key == 'source':
                self.store.update(self.project_id, source=str(replacement))
            elif key == 'narration':
                narration = json.loads(row['narration']); narration['path'] = str(replacement)
                self.store.update(self.project_id, narration=narration)
            elif key == 'logo':
                profile = self.store.profile_for(row['application'])
                if not profile:
                    raise ValueError('El perfil ya no está disponible.')
                self.store.save_profile(profile['id'], profile['name'], str(replacement), profile['position'], profile['size'], profile['opacity'])
            else:
                presentation = json.loads(row['presentation']); presentation[key] = str(replacement)
                self.store.update(self.project_id, presentation=presentation)
            self.refresh()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'No se pudo vincular el archivo', str(exc))
