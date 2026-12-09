#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" == Linux && "${QT_QPA_PLATFORM:-xcb}" == xcb ]] && command -v ldd >/dev/null; then
    plugin=$(.venv/bin/python -c 'import pathlib, PySide6; print(pathlib.Path(PySide6.__file__).parent / "Qt/plugins/platforms/libqxcb.so")')
    missing=$(ldd "$plugin" | grep 'not found' || true)
    if [[ -n "$missing" ]]; then
        printf 'Faltan bibliotecas necesarias para Qt (xcb):\n%s\n' "$missing" >&2
        if [[ "$missing" == *libxcb-cursor.so.0* ]]; then
            printf 'En Linux Mint instalá el paquete con: sudo apt install libxcb-cursor0\n' >&2
        fi
        exit 1
    fi
fi
exec .venv/bin/python main.py
