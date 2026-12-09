"""Selección del ejecutable para procesos auxiliares en modo fuente o empaquetado."""
from __future__ import annotations
import sys

WORKERS = {'transcription': 'app.services.transcription.worker', 'tts': 'app.services.tts.worker', 'export': 'app.services.export.worker'}


def worker_command(name: str, *args: str) -> tuple[str, list[str]]:
    """Devuelve programa y argumentos para iniciar un trabajador conocido."""
    if name not in WORKERS: raise ValueError('Proceso auxiliar desconocido.')
    if getattr(sys, 'frozen', False): return sys.executable, [f'--worker={name}', *args]
    return sys.executable, ['-m', WORKERS[name], *args]
