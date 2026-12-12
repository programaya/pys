# Rediseño visual de ProgramaYa Studio

## Diagnóstico y alcance

La interfaz usa PySide6/Qt Multimedia. La ventana principal contiene seis pestañas; las cuatro últimas alojan diálogos existentes como páginas. El panel de proyectos concentraba nueve botones y el estilo principal estaba incrustado en `window.py`, con estilos locales adicionales en la línea de tiempo y la muestra de título. La base SQLite almacena referencias a medios y los procesos de transcripción, locución y exportación se ejecutan fuera del hilo gráfico. Las operaciones de importación, extracción, diagnóstico y copias usan trabajadores; el estado de una tarea en curso condiciona la navegación.

Controles existentes inventariados: proyectos (crear, renombrar, duplicar, eliminar, perfiles, copias, recuperación, diagnóstico y registros); importación, reproducción, volumen, metadatos y archivos faltantes; extracción de audio o video; transcripción, edición, corrector, escenas, pausas, mejora e intercambio TXT; generación y reproducción de locución; recorte, sincronización, pistas, cortes y subtítulos; exportación, música, títulos, pantallas, marca de agua y subtítulos. Las acciones se conservan. La extracción actual no ofrece progreso porcentual ni cancelación, ni registra un resultado asociado para reproducirlo desde esa etapa.

## Plan y estado

1. Análisis y documentación: iniciado; mantener este inventario al modificar cada pantalla.
2. Sistema visual: paleta y estilos comunes en `app/ui/theme.py`; persisten estilos particulares para el subtítulo y la muestra de título.
3. Estructura: implementados buscador, panel plegable y redimensionable, menús de acciones y navegación inferior. Faltan menú contextual por proyecto, indicador de guardado fiable, ayuda y configuración existentes cuando haya acciones reales, y estados de etapas basados en condiciones verificables. Las pestañas actuales permanecen operativas.
4. Pantallas: importación reorganizada en dos columnas ajustables, con estado vacío y aviso de video faltante; extracción agrupada; libreto con proporción inicial 35/65 y progreso oculto en reposo; locución agrupada por configuración, generación y resultado; edición con vista previa a todo el ancho disponible, regla graduada y pistas debajo, y propiedades más abajo en un divisor vertical; exportación agrupada en pestañas desplazables. Faltan estados reales de etapas, vista previa y resumen más completos de exportación, y validación visual de todas las pantallas en las resoluciones solicitadas. No se presentan funciones nuevas como terminadas.
5. Verificación: pruebas Qt sin pantalla y pruebas funcionales disponibles; sigue pendiente la validación visual, audible y con proyectos y medios reales en Linux Mint.

## Criterios y paleta

Se priorizan controles existentes, textos en español argentino, contraste y foco visibles, superficies claras y reproductor oscuro. Paleta centralizada: principal `#2563EB`, hover `#1D4ED8`, navegación `#172B4D`, fondo `#F1F5F9`, panel `#FFFFFF`, borde `#CBD5E1`, texto `#1E293B`, secundario `#64748B`, éxito `#16A34A`, advertencia `#D97706`, error `#DC2626` y video `#0F172A`. Fuentes sugeridas Inter y Segoe UI con alternativa del sistema. Qt adapta la escala a la configuración del entorno.

## Componentes y decisiones técnicas

`theme.stylesheet()` define los estilos reutilizables y la propiedad `role=primary` destaca acciones. El buscador solo oculta elementos de la lista; conserva el orden y la selección usados por las operaciones actuales. Los botones de navegación cambian las pestañas existentes y, por tanto, conservan el bloqueo de salida durante tareas. No se modificaron SQLite ni los servicios multimedia. No se añadieron indicadores de éxito o controles sin funcionalidad.

## Archivos modificados en esta etapa

`app/ui/theme.py`, `app/ui/window.py`, `app/ui/script_dialog.py`, `app/ui/voice_dialog.py`, `app/ui/timeline_dialog.py`, `app/ui/export_dialog.py`, `tests/test_workflow_tabs.py`, este documento, README, PREMISAS, PENDIENTES, CHANGELOG y documentación técnica. En el árbol existen cambios previos de otras etapas que no se han descartado.

## Pruebas y problemas detectados

La pestaña Marcas visuales es una primera edición numérica de rectángulos, elipses y un puntero adicional para exportación; la selección sobre la imagen y su vista previa continúan pendientes.

Libreto se reorganizó en paneles separados con herramientas próximas al editor e indicador de guardado real. Locución usa columnas ajustables para configuración, generación y reproducción, con reloj basado en Qt. Se inspeccionaron capturas sin pantalla de ambas; sigue pendiente la validación real del escritorio y los medios.

Se corrigió el fondo oscuro heredado en los formularios de exportación observado en una captura del usuario. Una prueba con paleta oscura simulada verifica fondo y texto; falta verificarlo con el tema real del escritorio.

Se inspeccionó una captura sin pantalla a 1366 × 768 con reproductores simulados, que llevó a incorporar el estado vacío. Las 22 pruebas de interfaz pasaron después de reorganizar las pantallas; la presentación real no queda verificada por estas pruebas. Un intento con audio real no produjo imagen en este entorno; falta inspección en escritorio real y en 1366 × 768, 1600 × 900 y 1920 × 1080.

## Decisiones que requieren consulta

No se identificó necesidad de modificar lógica de negocio para los cambios aplicados. El formato y la política de archivos de proyectos portables siguen sin definir. Cualquier rediseño posterior que requiera modificar significativamente la lógica de negocio necesita autorización previa, conforme al pedido. Los criterios de «etapa completada» no están definidos para todas las etapas opcionales; no se inventan estados.
