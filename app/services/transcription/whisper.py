"""Transcripción local con faster-whisper y cancelación entre segmentos."""
from __future__ import annotations
import logging
import time
from pathlib import Path
from threading import Event
from collections.abc import Callable

log = logging.getLogger(__name__)


class Cancelled(Exception):
    """Señala que el usuario canceló sin guardar resultados parciales."""


def transcribe(source: Path, model_name: str, allow_download: bool, cancel: Event,
               progress: Callable[[float], None],
               stage: Callable[[str], None] = lambda _: None) -> list[dict]:
    """Transcribe en español sobre CPU; devuelve segmentos con inicio, fin y texto.

    Solo permite descargar el modelo si se autorizó. La cancelación se observa
    entre segmentos, no mientras se descarga o procesa un segmento.
    """
    stage('Preparando el motor de transcripción…')
    from faster_whisper import WhisperModel
    start = time.monotonic()
    log.info('Inicio de transcripción local; modelo=%s', model_name)
    if cancel.is_set(): raise Cancelled()
    stage('Buscando, descargando si hace falta y cargando el modelo…' if allow_download else 'Cargando el modelo local…')
    model = WhisperModel(model_name, device='cpu', compute_type='int8', local_files_only=not allow_download)
    if cancel.is_set(): raise Cancelled()
    stage('Procesando el audio; el avance aparecerá al reconocer segmentos…')
    segments, info = model.transcribe(str(source), language='es', vad_filter=False)
    result = []
    for segment in segments:
        if cancel.is_set(): raise Cancelled()
        result.append({'start': segment.start, 'end': segment.end, 'text': segment.text.strip()})
        if info.duration: progress(min(100.0, segment.end / info.duration * 100))
    if cancel.is_set(): raise Cancelled()
    log.info('Fin de transcripción: segmentos=%d duración=%.2fs', len(result), time.monotonic()-start)
    return result
