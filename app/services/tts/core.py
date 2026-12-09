"""Locución por proveedor, caché de fragmentos y ensamblado PCM con pausas."""
from __future__ import annotations
import hashlib
import json
import os
import re
import subprocess
import tempfile
import wave
from abc import ABC, abstractmethod
from pathlib import Path
from app.utils.system import system_environment
from typing import Callable

SCENE = re.compile(r'^\s*\[ESCENA:\s*([^\]\n]+)\]\s*$', re.IGNORECASE | re.MULTILINE)
PAUSE = re.compile(r'\[PAUSA:\s*(\d+(?:[.,]\d+)?)\s*s\]', re.IGNORECASE)


def script_hash(script: str) -> str:
    """Calcula una huella del libreto para advertir cuando cambia."""
    return hashlib.sha256(script.encode('utf-8')).hexdigest()


def scenes(script: str) -> list[tuple[str, str]]:
    """Divide el libreto por escenas sin asignar tiempos al video."""
    matches = list(SCENE.finditer(script)); result = []; begin = 0; title = 'Introducción'
    for match in matches:
        text = script[begin:match.start()].strip()
        if text: result.append((title, text))
        title = match.group(1).strip(); begin = match.end()
    text = script[begin:].strip()
    if text: result.append((title, text))
    return result


def chunks(scene: str, paragraph_pause: float) -> list[tuple[str, str | float]]:
    """Descompone voz y pausas explícitas o entre párrafos, sin leer etiquetas."""
    if not 0 <= paragraph_pause <= 10: raise ValueError('Pausa entre párrafos inválida.')
    out: list[tuple[str, str | float]] = []
    for index, paragraph in enumerate(re.split(r'\n\s*\n', scene.strip())):
        if index and paragraph_pause: out.append(('pause', paragraph_pause))
        pos = 0
        for match in PAUSE.finditer(paragraph):
            text = paragraph[pos:match.start()].strip()
            if text: out.append(('text', text))
            duration = float(match.group(1).replace(',', '.'))
            if not 0 <= duration <= 60: raise ValueError('Las pausas deben durar entre 0 y 60 segundos.')
            out.append(('pause', duration)); pos = match.end()
        text = paragraph[pos:].strip()
        if text: out.append(('text', text))
    if any(re.search(r'\[(?:PAUSA|ESCENA):', str(value), re.I) for kind, value in out if kind == 'text'):
        raise ValueError('Hay una marca de escena o pausa inválida. Revisá los corchetes y la duración.')
    return out


class TTSProvider(ABC):
    """Contrato para sintetizar un fragmento en un archivo de audio."""
    @abstractmethod
    def synthesize(self, text: str, destination: Path, voice: str, rate: int, pitch: int, volume: int) -> None:
        """Genera audio o lanza una excepción sin registrar el texto."""


class EdgeProvider(TTSProvider):
    """Adaptador experimental no oficial para edge-tts; requiere conexión."""
    def synthesize(self, text: str, destination: Path, voice: str, rate: int, pitch: int, volume: int) -> None:
        import edge_tts
        edge_tts.Communicate(text, voice, rate=f'{rate:+d}%', pitch=f'{pitch:+d}Hz', volume=f'{volume:+d}%').save_sync(str(destination))


def cached_fragment(provider: TTSProvider, cache: Path, text: str, voice: str, rate: int, pitch: int, volume: int, force: bool = False) -> Path:
    """Recupera un fragmento o lo genera atómicamente sin publicar archivos parciales."""
    cache.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps(['edge-tts-v1', text, voice, rate, pitch, volume], ensure_ascii=False).encode()).hexdigest()
    target = cache / f'{key}.mp3'
    if target.is_file() and target.stat().st_size and not force: return target
    fd, name = tempfile.mkstemp(prefix='tts-', suffix='.mp3', dir=cache); os.close(fd); temp = Path(name)
    try:
        provider.synthesize(text, temp, voice, rate, pitch, volume)
        if not temp.stat().st_size: raise RuntimeError('El proveedor no devolvió audio.')
        result = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_type', '-of', 'csv=p=0', str(temp)], capture_output=True, text=True, check=True, env=system_environment())
        if result.stdout.strip() != 'audio': raise RuntimeError('El proveedor devolvió audio inválido.')
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def render(script: str, cache: Path, destination: Path, voice: str, rate: int, pitch: int, volume: int, paragraph_pause: float, progress: Callable[[int, int], None], *, force: bool = False, provider: TTSProvider | None = None) -> None:
    """Sintetiza segmentos y genera WAV mono de 24 kHz sin sobrescribir destinos."""
    pieces = []
    for _, text in scenes(script): pieces.extend(chunks(text, paragraph_pause))
    if not any(kind == 'text' for kind, _ in pieces): raise ValueError('El libreto no contiene texto para locutar.')
    if destination.exists(): raise FileExistsError('El archivo de salida ya existe.')
    provider = provider or EdgeProvider()
    with tempfile.TemporaryDirectory(prefix='programaya-tts-') as tmp:
        output = Path(tmp) / 'audio.wav'
        with wave.open(str(output), 'wb') as wav:
            wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(24000)
            for index, (kind, value) in enumerate(pieces):
                if kind == 'pause': wav.writeframes(b'\0\0' * round(float(value) * 24000))
                else:
                    fragment = cached_fragment(provider, cache, str(value), voice, rate, pitch, volume, force)
                    result = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(fragment), '-f', 's16le', '-ac', '1', '-ar', '24000', '-'], capture_output=True, check=True, env=system_environment())
                    wav.writeframes(result.stdout)
                progress(index + 1, len(pieces))
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Se publica solo un WAV completo, sin sustituir un destino existente.
        import shutil
        fd, name = tempfile.mkstemp(prefix='.programaya-', suffix='.wav', dir=destination.parent)
        staging = Path(name)
        try:
            with os.fdopen(fd, 'wb') as dst, output.open('rb') as src:
                shutil.copyfileobj(src, dst)
            os.link(staging, destination)
        finally:
            staging.unlink(missing_ok=True)
