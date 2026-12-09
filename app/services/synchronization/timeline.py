"""Reglas de sincronización y exportación de subtítulos escritos por el usuario."""
from __future__ import annotations
import math
from pathlib import Path


def validate_clip(start: float, end: float, duration: float) -> None:
    """Valida el intervalo del video, expresado en segundos del original."""
    if not all(math.isfinite(v) for v in (start, end, duration)) or start < 0 or start >= end or end > duration + .001:
        raise ValueError('El recorte debe estar dentro del video y terminar después del inicio.')


def validate_cues(cues: list[dict], duration: float) -> None:
    """Rechaza tiempos inválidos o solapados; no modifica ni estima textos."""
    last_end = 0.0
    for index, cue in enumerate(cues, 1):
        try:
            start, end = float(cue['start']), float(cue['end'])
            text = str(cue['text']).strip()
        except (ValueError, TypeError, KeyError): raise ValueError(f'Subtítulo {index}: completá inicio, fin y texto.') from None
        if not math.isfinite(start) or not math.isfinite(end) or start < last_end or end <= start or end > duration + .001 or not text:
            raise ValueError(f'Subtítulo {index}: revisá texto y tiempos; deben estar ordenados, sin superposición y dentro del video.')
        last_end = end


def timestamp(seconds: float, vtt: bool) -> str:
    """Convierte segundos a tiempo SRT o WebVTT redondeado a milisegundos."""
    ms = round(seconds * 1000); hours, ms = divmod(ms, 3600000); minutes, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
    return f'{hours:02d}:{minutes:02d}:{sec:02d}{"." if vtt else ","}{ms:03d}'


def subtitle_text(cues: list[dict], duration: float, vtt: bool = False) -> str:
    """Devuelve subtítulos UTF-8; las marcas se refieren al video original."""
    validate_cues(cues, duration)
    lines = ['WEBVTT', ''] if vtt else []
    for i, cue in enumerate(cues, 1):
        lines.extend([str(i), f'{timestamp(float(cue["start"]), vtt)} --> {timestamp(float(cue["end"]), vtt)}', str(cue['text']).strip(), ''])
    return '\n'.join(lines) + '\n'


def export_subtitles(path: Path, cues: list[dict], duration: float, vtt: bool = False) -> None:
    """Escribe un archivo nuevo de subtítulos sin sobrescribir archivos existentes."""
    text = subtitle_text(cues, duration, vtt)
    with path.open('x', encoding='utf-8', newline='\n') as output: output.write(text)


def validate_cuts(cuts: list[dict], start: float, end: float) -> list[tuple[float, float]]:
    """Valida intervalos internos ordenados y devuelve segundos normalizados."""
    if len(cuts) > 100: raise ValueError('Se admiten hasta 100 cortes por proyecto.')
    result = []
    for index, cut in enumerate(cuts, 1):
        try: a, b = float(cut['start']), float(cut['end'])
        except (ValueError, TypeError, KeyError): raise ValueError(f'Corte {index}: indicá inicio y fin en segundos.') from None
        if not math.isfinite(a) or not math.isfinite(b) or a < start or b > end or b <= a:
            raise ValueError(f'Corte {index}: debe estar dentro del recorte y terminar después de su inicio.')
        if result and a < result[-1][1]: raise ValueError(f'Corte {index}: los cortes deben estar ordenados y no superponerse.')
        result.append((a, b))
    if sum(b-a for a, b in result) >= end-start-.001: raise ValueError('Los cortes no pueden eliminar todo el video.')
    return result
