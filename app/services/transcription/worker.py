"""Proceso aislado para transcripción: mensajes JSON por stdout, sin interfaz Qt."""
from __future__ import annotations
import json
import logging
import sys
from pathlib import Path
from threading import Event
from app.services.transcription.whisper import transcribe

PREFIX = 'PROGRAMAYA_EVENT:'


def emit(kind: str, value: object) -> None:
    """Envía un evento delimitado por línea al proceso de interfaz."""
    print(PREFIX + json.dumps({'type': kind, 'value': value}, ensure_ascii=False), flush=True)


def main() -> int:
    """Procesa argumentos internos y devuelve éxito o error al proceso padre."""
    try:
        source, model, mode = sys.argv[1:4]
        result = transcribe(Path(source), model, mode == 'download', Event(),
                            lambda value: emit('progress', value),
                            lambda value: emit('stage', value))
        emit('result', result)
        return 0
    except Exception as exc:
        logging.exception('Falló el proceso de transcripción')
        emit('error', str(exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
