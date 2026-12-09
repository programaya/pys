#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Se requiere Python 3.11 o superior"'
command -v ffmpeg >/dev/null || { echo 'Falta FFmpeg; instalalo con el gestor de paquetes del sistema.'; exit 1; }
command -v ffprobe >/dev/null || { echo 'Falta FFprobe; instalalo con el gestor de paquetes del sistema.'; exit 1; }
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
echo 'Instalación terminada. Ejecutá scripts/run.sh'
