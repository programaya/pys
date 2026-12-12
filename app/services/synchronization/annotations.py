"""Validación y tiempos de las marcas visuales sobre el video original."""
from __future__ import annotations
import math


def validate_annotations(items: object, duration: float) -> list[dict]:
    """Normaliza marcas visuales sin modificar la entrada."""
    if not isinstance(items, list) or len(items) > 100:
        raise ValueError('Se admiten hasta 100 marcas visuales.')
    result = []
    for index, item in enumerate(items, 1):
        try:
            kind, color = item['kind'], item['color']
            values = {key: float(item[key]) for key in ('start', 'end', 'x', 'y', 'width', 'height')}
        except (KeyError, TypeError, ValueError):
            raise ValueError(f'Marca {index}: completá sus tiempos y posición.') from None
        if kind not in ('rectangle', 'ellipse', 'pointer') or color not in ('red', 'yellow', 'green', 'blue', 'white'):
            raise ValueError(f'Marca {index}: forma o color inválidos.')
        if (not all(math.isfinite(value) for value in values.values())
                or not 0 <= values['start'] < values['end'] <= duration
                or not 0 <= values['x'] < 100 or not 0 <= values['y'] < 100
                or values['width'] <= 2 or values['height'] <= 2
                or values['x'] + values['width'] > 100 or values['y'] + values['height'] > 100):
            raise ValueError(f'Marca {index}: los tiempos y el área deben estar dentro del video.')
        result.append({'kind': kind, 'color': color, **values})
    return result


def visible_intervals(item: dict, start: float, end: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Mapea una marca del video original a fragmentos tras recorte y cortes."""
    pieces = []
    cursor = start
    removed = 0.0
    for cut_start, cut_end in [*cuts, (end, end)]:
        left, right = max(cursor, item['start']), min(cut_start, item['end'])
        if left < right:
            pieces.append((left - start - removed, right - start - removed))
        removed += cut_end - cut_start
        cursor = cut_end
    return pieces
