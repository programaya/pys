"""Operaciones multimedia mediante procesos FFmpeg sin intérprete de comandos."""
from __future__ import annotations
import json
import logging
import os
import tempfile
import subprocess
import time
from pathlib import Path
from app.utils.system import system_environment

log = logging.getLogger(__name__)


def probe(path: Path) -> dict:
    """Inspecciona el archivo con FFprobe; lanza ValueError ante medios inválidos."""
    if not path.is_file():
        raise ValueError('El archivo no existe o no es accesible.')
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], capture_output=True, text=True, check=True, env=system_environment())
    info = json.loads(result.stdout)
    if not any(s.get('codec_type') == 'video' for s in info.get('streams', [])):
        raise ValueError('El archivo no contiene una pista de video.')
    return info


def separate(source: Path, destination: Path, audio: bool) -> None:
    """Extrae el primer video sin recomprimir o el primer audio a WAV, sin sobrescribir.

    FFmpeg devuelve error cuando el contenedor no admite la pista o no hay espacio.
    """
    if source.resolve() == destination.resolve() or destination.exists():
        raise ValueError('El destino ya existe o coincide con el archivo original.')
    if not destination.parent.is_dir():
        raise ValueError('La carpeta de destino no existe.')
    fd, name = tempfile.mkstemp(prefix='.programaya-extraer-', suffix=destination.suffix, dir=destination.parent)
    os.close(fd)
    staging = Path(name)
    try:
        args = ['ffmpeg', '-nostdin', '-y', '-v', 'error', '-i', str(source)]
        args += ['-map', '0:a:0', '-vn', '-c:a', 'pcm_s16le'] if audio else ['-map', '0:v:0', '-an', '-c:v', 'copy']
        args.append(str(staging))
        log.info('Inicio FFmpeg: extracción de %s', 'audio' if audio else 'video')
        started = time.monotonic()
        result = subprocess.run(args, capture_output=True, text=True, env=system_environment())
        log.info('Fin FFmpeg: código=%s duración=%.2fs', result.returncode, time.monotonic()-started)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'FFmpeg no pudo procesar el archivo.')
        os.link(staging, destination)
    finally:
        staging.unlink(missing_ok=True)
