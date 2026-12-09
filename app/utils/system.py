"""Entorno para ejecutar herramientas del sistema desde un paquete congelado."""
from __future__ import annotations
import os
import sys


def system_environment() -> dict[str, str]:
    """Restaura la búsqueda de bibliotecas del usuario para FFmpeg y FFprobe."""
    env = os.environ.copy()
    if getattr(sys, 'frozen', False) and sys.platform.startswith('linux'):
        original = env.get('LD_LIBRARY_PATH_ORIG')
        if original is None: env.pop('LD_LIBRARY_PATH', None)
        else: env['LD_LIBRARY_PATH'] = original
    return env
