# Premisas y decisiones

- La aplicación es local y la primera fase no envía datos a Internet.
- SQLite guarda las referencias y metadatos, no los medios originales. El proyecto no es portable si se mueve su video.
- El video se extrae con copia de flujo a Matroska; el primer audio se decodifica a WAV. El destino debe ser nuevo.
- Las operaciones de FFmpeg y FFprobe se ejecutan con argumentos separados, sin shell, en un trabajador Qt.
- PySide6 6.8 admite Python 3.11/3.12 según la documentación oficial de Qt; su distribución y licencias deben revisarse antes de distribuir el producto.
- La recuperación consiste actualmente en persistir cada cambio confirmado en SQLite. No hay recuperación de una extracción interrumpida.

- La transcripción original no modifica el libreto. Cambiar de video confirma la eliminación de la transcripción anterior y conserva el libreto.
- Se permite la descarga de modelos solo luego de una confirmación; la opción local impide descargas.

- PyAV se fija temporalmente en 18.1.1 porque faster-whisper 1.2.1 usa un argumento retirado en PyAV 19; revisar al actualizar faster-whisper.

- Las marcas `[ESCENA: nombre]` y `[PAUSA: segundos s]` forman parte del libreto y se exportan a TXT; no tienen tiempos asociados al video. La estimación excluye las marcas del conteo de palabras y suma las pausas.
- La revisión ortográfica usa Hunspell local y el diccionario es_AR si están disponibles; no cambia palabras automáticamente.
- Las propuestas de IA solo sustituyen el libreto con acción expresa; se preservan las marcas y se pide confirmación antes de enviar texto. Las claves de OpenAI no se guardan.

- La locución externa se referencia sin copiar ni modificar el original. La locución sintética se guarda como WAV; los fragmentos MP3 se cachean por texto y parámetros fuera del repositorio. Regenerar una escena fuerza su actualización en caché; la locución completa debe ensamblarse nuevamente.
- Edge TTS es experimental, no oficial, requiere Internet y consentimiento por operación. No se garantiza su disponibilidad ni autorización comercial.

- La sincronización inicial usa tiempos del video original y una locución completa desplazable; no supone que los tiempos de la transcripción correspondan al libreto. Los subtítulos se editan manualmente y se exportan con tiempos del video original. El recorte todavía es una configuración de vista previa, no modifica el archivo.

- La exportación usa una locución completa y rechaza un recorte que la trunque. El MP4 se publica mediante enlace exclusivo desde un archivo temporal; no se sobrescribe un destino existente. Los subtítulos seleccionables se recortan y desplazan al inicio del video exportado.

- Al abrir la aplicación se crea como máximo una copia SQLite por día en el directorio de datos. Las copias incluyen solo la base, no medios; no se eliminan automáticamente. La recuperación crea otro proyecto y mantiene los datos actuales.
- Las extracciones FFmpeg se publican solo tras completarse, desde un temporal en el mismo directorio, y no sobrescriben el destino.

- Los perfiles se vinculan al nombre de aplicación del proyecto y conservan rutas de logos externos. La marca de agua es opcional; su tamaño es un máximo relativo al ancho y también se limita al 40 % de la altura. Los logos no se amplían. Al recuperar un proyecto se importa el perfil de la copia solo si no existe uno con ese nombre.

- Los subtítulos generados proceden de transcribir la locución, no de copiar los tiempos de la voz original; son aproximados y requieren revisión. La introducción y el cierre agregan pantallas de duración configurable y el audio se desplaza para conservar la sincronización.
- La compilación experimental Linux se crea en una carpeta nueva sin eliminar otras compilaciones; los modelos y FFmpeg no están incluidos.

- La extensión opcional congela solamente el último fotograma del recorte, hasta un máximo de 300 segundos, cuando la locución no entra; no acelera ni recorta la voz.

- Los intervalos a quitar se guardan con tiempos del video original. Para no cortar palabras ni subtítulos, la exportación rechaza cortes que atraviesen la locución completa o un subtítulo incluido; los tiempos posteriores se desplazan al exportar.

- La separación de audio es opcional: la transcripción puede procesar directamente el video importado. Las etapas integradas se actualizan al volver a abrir su pestaña.

- La música de fondo es opcional, se mezcla con la locución desde el inicio del video final y se repite hasta completarlo. La ruta externa y el volumen se conservan por proyecto; la vista previa no incluye la mezcla.

- La instalación de producción usa directorios configurados mediante `PROGRAMAYA_DATA_DIR` y `PROGRAMAYA_PROJECTS_DIR`; desarrollo conserva su ubicación habitual. Las carpetas de proyecto se identifican por ID estable y los medios importados se referencian, sin copiarse automáticamente.

- El título inicial se superpone a la imagen del video después de la introducción opcional; no extiende su duración y termina al finalizar el contenido si se solicitó más tiempo.

- Las marcas de la vista previa usan posiciones del video original y modifican los mismos tiempos editables de recorte e intervalos; no alteran el archivo original.

- Introducción y cierre admiten texto opcional, imagen y video; la imagen precede al video, cuya duración completa se agrega. El audio de estos clips no se incorpora y los archivos externos deben permanecer accesibles.

- Seleccionar un archivo de introducción o cierre activa su pantalla; desactivar la casilla permite excluirla sin borrar la selección.
