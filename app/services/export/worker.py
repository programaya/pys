"""Proceso de exportación: recibe JSON por stdin y emite progreso por stdout."""
from __future__ import annotations
import json
import signal
import sys
from app.services.export.render import ExportCancelled, export

PREFIX = 'PROGRAMAYA_EXPORT:'
_cancelled = False


def cancel(signum, frame):
    """Solicita cancelar y deja que FFmpeg termine y se limpien temporales."""
    global _cancelled
    _cancelled = True


def emit(kind: str, value: object) -> None:
    print(PREFIX + json.dumps({'type': kind, 'value': value}, ensure_ascii=False), flush=True)


def main() -> int:
    signal.signal(signal.SIGTERM, cancel)
    try:
        job = json.load(sys.stdin)
        result = export(job, lambda value: emit('progress', value), lambda: _cancelled)
        emit('result', result); return 0
    except ExportCancelled:
        emit('cancelled', True); return 2
    except Exception as exc:
        emit('error', str(exc)); return 1

if __name__ == '__main__': sys.exit(main())
