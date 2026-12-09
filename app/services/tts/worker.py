"""Proceso de locución con solicitudes JSON por stdin y eventos por stdout."""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path
from app.utils.system import system_environment
from app.services.tts.core import render

PREFIX = 'PROGRAMAYA_TTS:'


def emit(kind: str, value: object) -> None:
    """Emite un evento JSON sin imprimir texto del libreto."""
    print(PREFIX + json.dumps({'type': kind, 'value': value}, ensure_ascii=False), flush=True)


def main() -> int:
    """Inspecciona o genera audio según la solicitud recibida."""
    try:
        job = json.load(sys.stdin)
        if job['type'] == 'probe':
            path = Path(job['path'])
            if not path.is_file(): raise ValueError('No se encuentra el audio seleccionado.')
            result = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_type:format=duration', '-of', 'json', str(path)], capture_output=True, text=True, check=True, env=system_environment())
            data = json.loads(result.stdout)
            if not data.get('streams'): raise ValueError('El archivo no contiene una pista de audio.')
            emit('result', {'path': str(path.resolve()), 'duration': data.get('format', {}).get('duration')})
        elif job['type'] == 'export':
            import shutil
            source = Path(job['path']); destination = Path(job['output'])
            if source.resolve() == destination.resolve() or destination.exists():
                raise ValueError('El destino existe o coincide con el archivo original.')
            created = False
            try:
                with source.open('rb') as src:
                    with destination.open('xb') as dst:
                        created = True
                        shutil.copyfileobj(src, dst)
            except Exception:
                if created: destination.unlink(missing_ok=True)
                raise
            emit('result', {'path': str(destination)})
        else:
            render(job['script'], Path(job['cache']), Path(job['output']), job['voice'], job['rate'], job['pitch'], job['volume'], job['paragraph_pause'], lambda done, total: emit('progress', [done, total]), force=job.get('force', False))
            emit('result', {'path': job['output']})
        return 0
    except Exception as exc:
        emit('error', f'{type(exc).__name__}: {exc}')
        return 1


if __name__ == '__main__': sys.exit(main())
