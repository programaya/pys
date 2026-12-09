#!/usr/bin/env bash
# Instala un paquete ya construido sin reemplazar aplicaciones ni datos existentes.
set -euo pipefail
if [[ $# -lt 1 || $# -gt 2 ]]; then
    printf 'Uso: %s CARPETA_DEL_PAQUETE [CARPETA_DE_PRODUCCION]\n' "$0" >&2
    exit 2
fi
bundle=$(realpath "$1")
production=${2:-"$HOME/ProgramaYaStudio"}
production=$(realpath -m "$production")
apps_dir=${XDG_DATA_HOME:-"$HOME/.local/share"}/applications
desktop="$apps_dir/programaya-studio.desktop"
if [[ ! -x "$bundle/ProgramaYaStudio" ]]; then printf 'No se encontró el ejecutable en %s\n' "$bundle" >&2; exit 1; fi
if [[ -e "$production" || -e "$desktop" ]]; then
    printf 'La carpeta de producción o el acceso del menú ya existe. No se reemplazó nada.\n' >&2; exit 1
fi
mkdir -p "$production" "$apps_dir"
cp -a "$bundle" "$production/aplicacion"
mkdir -p "$production/datos" "$production/proyectos"
launcher="$production/iniciar.sh"
{
    printf '#!/usr/bin/env bash\nset -euo pipefail\n'
    printf 'export PROGRAMAYA_DATA_DIR=%q\n' "$production/datos"
    printf 'export PROGRAMAYA_PROJECTS_DIR=%q\n' "$production/proyectos"
    printf 'exec %q "$@"\n' "$production/aplicacion/ProgramaYaStudio"
} > "$launcher"
chmod +x "$launcher"
# Escapar comillas y barras invertidas según la sintaxis de Exec de escritorio.
exec_path=${launcher//\\/\\\\}
exec_path=${exec_path//\"/\\\"}
exec_path=${exec_path//\$/\\\$}
exec_path=${exec_path//\`/\\\`}
exec_path=${exec_path//%/%%}
cat > "$desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ProgramaYa Studio
Comment=Creación de videotutoriales
Exec="$exec_path"
Icon=applications-multimedia
Terminal=false
Categories=AudioVideo;Video;
StartupNotify=true
EOF
chmod 644 "$desktop"
if command -v update-desktop-database >/dev/null; then update-desktop-database "$apps_dir" || true; fi
printf 'Instalación: %s\nAcceso del menú: %s\n' "$production" "$desktop"
