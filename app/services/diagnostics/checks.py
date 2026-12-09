"""Comprobaciones locales de dependencias sin incluir contenido ni credenciales."""
from __future__ import annotations
import importlib.metadata
import shutil
import subprocess
import sys
from pathlib import Path
from app.utils.system import system_environment
from app.services.spelling import SpellChecker


def report(data_dir: Path) -> str:
    """Devuelve un informe legible de versiones y capacidad de almacenamiento."""
    lines = [f'Python: {sys.version.split()[0]}']
    for package in ('PySide6', 'faster-whisper', 'av', 'edge-tts'):
        try: lines.append(f'{package}: {importlib.metadata.version(package)}')
        except importlib.metadata.PackageNotFoundError: lines.append(f'{package}: no instalado')
    for executable in ('ffmpeg', 'ffprobe'):
        program = shutil.which(executable)
        if not program: lines.append(f'{executable}: no disponible'); continue
        try:
            result = subprocess.run([program, '-version'], capture_output=True, text=True, timeout=8, check=True, env=system_environment())
            lines.append(f'{executable}: {result.stdout.splitlines()[0]}')
        except (OSError, subprocess.SubprocessError, IndexError): lines.append(f'{executable}: error al consultar versión')
    try:
        checker = SpellChecker(); checker.close(); lines.append('Diccionario español argentino: disponible')
    except (OSError, RuntimeError): lines.append('Diccionario español argentino: no disponible')
    try: lines.append(f'Espacio libre en datos: {shutil.disk_usage(data_dir).free / 1073741824:.2f} GiB')
    except OSError: lines.append('Espacio libre en datos: no disponible')
    lines.append('El informe no comprueba conexiones externas ni reproduce audio.')
    return '\n'.join(lines)
