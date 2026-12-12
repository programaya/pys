#!/usr/bin/env bash
# Construye un directorio nuevo; no reemplaza ni borra compilaciones anteriores.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Linux ]]; then echo 'Este script está destinado a Linux.' >&2; exit 1; fi
if ! .venv/bin/python -c 'import PyInstaller' 2>/dev/null; then
  echo 'Falta PyInstaller. Instalalo en .venv: .venv/bin/python -m pip install -r requirements-build.txt' >&2; exit 1
fi
base=${1:-"$PWD/dist"}
mkdir -p "$base"
build_dir=$(mktemp -d "$base/programaya-build-XXXXXXXX")
echo "Compilando en $build_dir"
.venv/bin/python -m PyInstaller --noconfirm --log-level WARN --onedir --name ProgramaYaStudio \
  --workpath "$build_dir/work" --distpath "$build_dir/dist" --specpath "$build_dir" \
  --add-data "$PWD/app/ui/assets:app/ui/assets" \
  --hidden-import app.services.transcription.worker --hidden-import app.services.tts.worker --hidden-import app.services.export.worker \
  --collect-all faster_whisper --collect-all ctranslate2 --collect-all av --collect-all edge_tts main.py
printf 'Paquete creado en: %s/dist/ProgramaYaStudio\n' "$build_dir"
