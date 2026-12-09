"""Marcas legibles y estimación temporal del libreto, sin asignar tiempos de video."""
from __future__ import annotations
import re

SCENE = re.compile(r'^\s*\[ESCENA:\s*(.*?)\]\s*$', re.IGNORECASE | re.MULTILINE)
PAUSE = re.compile(r'\[PAUSA:\s*(\d+(?:[.,]\d+)?)\s*s\]', re.IGNORECASE)


def estimate(text: str, words_per_minute: int = 130) -> tuple[int, float]:
    """Devuelve cantidad de palabras y segundos estimados, sumando pausas explícitas."""
    if words_per_minute <= 0:
        raise ValueError('La velocidad debe ser positiva.')
    seconds = sum(float(m.group(1).replace(',', '.')) for m in PAUSE.finditer(text))
    spoken = PAUSE.sub(' ', SCENE.sub(' ', text))
    words = len(spoken.split())
    return words, words * 60 / words_per_minute + seconds


def scene_marker(title: str) -> str:
    """Devuelve un encabezado de escena sin permitir saltos ni corchetes."""
    title = title.strip()
    if not title or any(c in title for c in '\n\r[]'):
        raise ValueError('Indicá un nombre de escena sin corchetes ni saltos de línea.')
    return f'[ESCENA: {title}]'


def pause_marker(seconds: float) -> str:
    """Representa una pausa de hasta 60 segundos sin modificar el texto hablado."""
    if not 0.1 <= seconds <= 60:
        raise ValueError('La pausa debe durar entre 0,1 y 60 segundos.')
    return f'[PAUSA: {seconds:g} s]'
