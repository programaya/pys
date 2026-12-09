# Arquitectura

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

El título inicial se valida en el trabajador de exportación y se dibuja sobre el contenido mediante drawtext y un archivo temporal UTF-8, antes de agregar las pantallas. Sus ajustes se guardan en la presentación del proyecto.

La barra de vista previa representa las marcas de recorte e intervalos a partir de los controles existentes; los botones fijan tiempos usando la posición del reproductor y no crean un formato adicional de persistencia.

Las pantallas opcionales admiten una imagen de duración configurada y un video completo consecutivo. El proceso de exportación inspecciona los archivos externos, compone sus imágenes sobre las pantallas y desplaza locución y subtítulos según la duración resultante; no utiliza el audio de los clips.

La selección de un archivo de pantalla activa su casilla en la interfaz, evitando que una selección quede excluida silenciosamente.

Al abrir una configuración anterior sin versión de activación, una imagen o video guardado activa la pantalla correspondiente. Las configuraciones nuevas conservan la desactivación explícita.
