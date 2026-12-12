#!/usr/bin/env bash
# Actualiza solo el ejecutable de producción y conserva la versión anterior.
set -euo pipefail
if [[ $# -ne 2 ]]; then
    printf 'Uso: %s CARPETA_DEL_PAQUETE CARPETA_DE_PRODUCCION\n' "$0" >&2
    exit 2
fi
bundle=$(realpath "$1")
production=$(realpath "$2")
if [[ ! -x "$bundle/ProgramaYaStudio" || ! -x "$production/aplicacion/ProgramaYaStudio" || ! -f "$production/iniciar.sh" ]]; then
    printf 'No se encontró un paquete o instalación de producción válidos.\n' >&2; exit 1
fi
if pgrep -f "^${production}/aplicacion/ProgramaYaStudio([[:space:]]|$)" >/dev/null; then
    printf 'Cerrá ProgramaYa Studio antes de actualizar la aplicación.\n' >&2; exit 1
fi
staging=$(mktemp -d "$production/aplicacion-nueva-XXXXXXXX")
printf 'Preparando aplicación nueva en %s\n' "$staging"
cp -a "$bundle/." "$staging/"
if [[ ! -x "$staging/ProgramaYaStudio" ]]; then
    printf 'La copia no contiene el ejecutable. Se conserva la instalación actual.\n' >&2; exit 1
fi
backup=$(mktemp -d "$production/aplicacion-anterior-XXXXXXXX")
mv "$production/aplicacion" "$backup/aplicacion"
if ! mv "$staging" "$production/aplicacion"; then
    mv "$backup/aplicacion" "$production/aplicacion"
    printf 'No se pudo activar la copia. Se restauró la aplicación anterior.\n' >&2; exit 1
fi
printf 'Aplicación actualizada: %s/aplicacion\nVersión anterior: %s/aplicacion\n' "$production" "$backup"
