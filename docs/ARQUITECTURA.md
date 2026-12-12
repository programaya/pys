# Arquitectura

La tabla SQLite script_versions guarda instantáneas manuales por proyecto. La restauración conserva primero el texto actual; eliminar el proyecto elimina sus versiones. El respaldo SQLite incluye la tabla, y la recuperación individual y duplicación trasladan el historial.

La revisión de subtítulos calcula caracteres por segundo y señala como orientación velocidades superiores a 20.

El editor navega entre filas de subtítulos y reutiliza la búsqueda de la vista previa. La exportación TXT abre el destino en modo exclusivo para evitar sobrescrituras.

El editor calcula avisos orientativos para la fila de subtítulos seleccionada y permite desplazar el reproductor al inicio; no modifica las validaciones ni la persistencia de la línea de tiempo.

El formulario de exportación actualiza un resumen a partir de sus controles y los subtítulos guardados; la comprobación final permanece en el trabajador. La apertura del resultado comprueba la respuesta de Qt y muestra un aviso si falla.

La vista previa final reutiliza el trabajador de exportación con un destino en un directorio temporal propio del diálogo. El resultado se abre mediante el reproductor del sistema y no actualiza el estado ni el resultado exportado; los temporales se limpian al destruir el diálogo o finalizar normalmente el proceso.

El tema común define los estados de las casillas y los indicadores de desplazamiento; el icono SVG de la marca se incluye en el paquete Linux.

Los encabezados de tablas usan colores explícitos y la etiqueta de subtítulos muestra un mensaje cuando no hay subtítulo activo. Ese mensaje solo pertenece a la interfaz.

El actualizador prepara el paquete en un directorio nuevo de producción, guarda la aplicación anterior y activa la copia; no modifica los directorios de datos y proyectos ni el lanzador.

Las marcas visuales se guardan en la línea de tiempo como forma, color, tiempos originales y porcentajes del cuadro. El trabajador valida los valores, mapea sus intervalos a los segmentos conservados y compone imágenes transparentes sobre el video final, después de las pantallas y antes de la marca de agua. La vista previa no representa aún esas marcas.

La regla temporal calcula marcas a partir de la duración del video original y el ancho del control; comparte los márgenes horizontales de las pistas y no modifica los datos del proyecto.

Los paneles de Libreto y Locución usan divisores ajustables. El estado de guardado del libreto se actualiza al confirmar la escritura o al fallar; el reloj de locución usa las señales del reproductor, sin consultar medios en el hilo gráfico.

Las secciones desplazables de exportación tienen una superficie clara explícita en el tema común, para no heredar un fondo oscuro del sistema con texto oscuro.

La paleta Qt y los estilos comunes viven en `app/ui/theme.py`; la ventana conserva la navegación y los procesos existentes. El plan y los riesgos del rediseño se detallan en `REDISENO_VISUAL.md`.

Los diálogos de edición y exportación distribuyen los controles existentes en paneles y pestañas sin cambiar el formato de persistencia ni los trabajadores. En edición un divisor vertical coloca la vista previa sobre las propiedades y permite ajustar sus alturas.

Las pistas forman parte del panel de vista previa, antes de las pestañas de propiedades; el lienzo define explícitamente el fondo y el color de texto para evitar contrastes dependientes del tema del sistema.

El trabajador de exportación valida la duración de fundido de música y aplica filtros FFmpeg de entrada y salida sobre la música antes de mezclarla con la locución. La duración se limita a la mitad del resultado completo.

El editor de sincronización usa ayudas emergentes Qt en la vista previa, barra de posición, pistas y tablas; conserva los avisos de estado de locución visibles.

El editor de sincronización dibuja un resumen local de pistas a partir del recorte, duración informada por Qt para la voz, música configurada y tablas de subtítulos y cortes. Se actualiza con las ediciones y la posición; el clic o arrastre solicita el desplazamiento mediante el mismo control de reproducción. No modifica el modelo ni procesa medios.

Al hacer clic en un intervalo válido de subtítulo o corte, el resumen selecciona la fila correspondiente mediante un mapa de índices que omite los intervalos incompletos.

Shift y arrastre solicita desplazar el intervalo completo al soltar. El diálogo valida una copia de la pista y, para cortes, la locución de duración conocida, antes de actualizar ambas celdas y guardar. La exportación conserva sus validaciones propias.

El arrastre con Shift cerca de un extremo solicita cambiar solo ese extremo; comparte validación y persistencia con el desplazamiento completo.


El diálogo de exportación comprueba la existencia del video, la locución y los medios opcionales activos antes de iniciar el trabajador. Esta comprobación no reemplaza las validaciones del proceso de exportación.

El diálogo de archivos faltantes consulta las rutas guardadas del proyecto y del perfil asociado. Tras confirmar la selección, actualiza solo la referencia correspondiente; conserva metadatos y datos temporales, y no verifica identidad mediante huellas.

`main.py` inicia Qt y logging; `app/store.py` persiste proyectos en SQLite; `app/services/media.py` encapsula FFprobe y FFmpeg; `app/ui/window.py` contiene la interfaz y un trabajador Qt. Los archivos fuente se referencian por ruta absoluta. Las operaciones multimedia corren en otro hilo y FFmpeg no utiliza shell. La interfaz no expone funciones futuras como si estuvieran disponibles. La versión actual no cancela procesos en curso.

La fase 2 agrega `app/ui/script_dialog.py` y `app/services/transcription/whisper.py`. Los segmentos y el libreto se guardan en columnas independientes de SQLite, migradas al abrir una base anterior. Whisper se ejecuta en CPU con int8 en un proceso independiente, controlado por QProcess; sus etapas y segmentos se comunican mediante eventos JSON. La cancelación termina el proceso.

El libreto conserva escenas y pausas como marcas textuales interpretables por `app/services/script.py`. La ortografía utiliza la API C de Hunspell y QSyntaxHighlighter cuando están disponibles. Los proveedores de mejora usan una interfaz común y se consultan en un trabajador Qt; el diálogo exige consentimiento de envío y revisión antes de aplicar.

La fase 3 agrega `app/services/tts/core.py`, el proceso `worker.py` y `app/ui/voice_dialog.py`. Los trabajos se envían por stdin, no como argumentos; el proceso valida audio mediante FFprobe, sintetiza fragmentos con un proveedor sustituible, cachea resultados y ensambla WAV con FFmpeg. SQLite guarda una referencia y huella del libreto.

La fase 4 inicial incorpora `app/services/synchronization/timeline.py` y `app/ui/timeline_dialog.py`. SQLite guarda tiempos de recorte, posición de la locución y subtítulos editables manuales o transcritos de la locución. La vista previa usa dos reproductores Qt con corrección periódica aproximada y muestra el subtítulo activo debajo del video.

La exportación inicial usa `app/ui/export_dialog.py` y `app/services/export/worker.py` con `render.py`: procesos FFprobe y FFmpeg ejecutados con argumentos separados, progreso por eventos JSON, cancelación cooperativa, comprobación de pistas y duración, y publicación exclusiva del MP4. Los resultados se guardan en SQLite.

La recuperación usa `app/services/recovery/backups.py`: copia en segundo plano mediante la API backup de SQLite, verificación de integridad y publicación sin sobrescritura. Una restauración inserta otro registro en la base activa. `app/services/diagnostics/checks.py` reúne dependencias y espacio local sin red. La copia no incluye archivos multimedia externos.

La tabla SQLite `profiles` guarda referencias a imágenes y parámetros de marca de agua; el vínculo es el nombre de aplicación del proyecto. `app/ui/profiles_dialog.py` administra perfiles. La exportación procesa el logo como una entrada FFmpeg separada y aplica escalado y composición sin interpolar rutas en filtros. Las copias incluyen los registros pero no las imágenes.

La exportación admite pantallas de inicio y cierre con tpad/drawtext, texto mediante archivos temporales y expansión desactivada, y subtítulos seleccionables o permanentes con estilos acotados. Los trabajadores se despachan mediante `app/utils/workers.py` tanto desde Python como desde el ejecutable PyInstaller.

Los cortes internos se representan como intervalos del video original; el exportador valida que no atraviesen voz ni subtítulos, concatena las porciones conservadas y desplaza los tiempos de audio y texto posteriores. La vista previa salta los intervalos marcados.

La ventana principal integra los editores existentes como etapas dentro de pestañas. Al cambiar de etapa, cierra el editor activo para guardar sus datos y vuelve a construir el siguiente con los datos actuales del proyecto. Los procesos en curso impiden abandonar su etapa hasta completar o cancelar.

La exportación puede recibir una ruta externa de música y su volumen; FFmpeg repite la pista y la mezcla con la locución retrasada, sin alterar los originales. Los ajustes se guardan en la presentación del proyecto.

El lanzador de producción configura un directorio de datos y otro de proyectos independientes mediante variables de entorno heredadas por los procesos auxiliares. Cada ID tiene subcarpetas para materiales, audio, subtítulos y videos terminados; la base mantiene referencias externas como antes. El instalador rehúsa reemplazar instalaciones y accesos existentes.


La barra de vista previa representa las marcas de recorte e intervalos a partir de los controles existentes; los botones fijan tiempos usando la posición del reproductor y no crean un formato adicional de persistencia.

Las pantallas opcionales admiten una imagen de duración configurada y un video completo consecutivo. El proceso de exportación inspecciona los archivos externos, compone sus imágenes sobre las pantallas y desplaza locución y subtítulos según la duración resultante; no utiliza el audio de los clips.

La selección de un archivo de pantalla activa su casilla en la interfaz, evitando que una selección quede excluida silenciosamente.

Al abrir una configuración anterior sin versión de activación, una imagen o video guardado activa la pantalla correspondiente. Las configuraciones nuevas conservan la desactivación explícita.

La exportación valida colores hexadecimales y compone fondos de pantalla y de texto mediante filtros FFmpeg.

La locución normaliza sus marcas de tiempo antes de aplicar el retraso de la introducción; la música comienza en el primer fotograma. El título adicional ya no se exporta y sus datos antiguos se conservan.
