# Premisas y decisiones

El historial del libreto se crea manualmente y no tiene retención automática. Restaurar guarda primero el texto actual no vacío. Las versiones pertenecen al proyecto y se eliminan al eliminarlo; la recuperación individual y la duplicación también las trasladan.

La revisión de subtítulos calcula caracteres por segundo y señala como orientación velocidades superiores a 20.

La navegación secuencial de subtítulos no inicia la reproducción automáticamente. La exportación de libreto crea el destino de forma exclusiva y rechaza archivos existentes.

La revisión seleccionada de subtítulos usa como referencias orientativas 1–7 segundos y 42 caracteres por línea; avisa de superposiciones inmediatas y no cambia ni bloquea los datos. La reproducción conserva la sincronización aproximada existente.

El resumen de exportación refleja los controles activos y la cantidad de subtítulos guardados; no sustituye las validaciones del trabajador ni garantiza que los archivos sean legibles.

La vista previa final usa el mismo procesamiento y validaciones que la exportación, guarda copias temporales y las abre con el reproductor del sistema. No registra un resultado exportado; requiere espacio y tiempo de procesamiento y puede dejar temporales ante una interrupción abrupta.

- Los controles de selección y desplazamiento usan colores explícitos para no depender del contraste del tema del sistema.

- La franja bajo la vista previa identifica el subtítulo activo o informa que no hay uno; el mensaje informativo no se exporta.

- La actualización de producción reemplaza solo la carpeta de aplicación tras preparar la copia nueva, conserva la versión anterior y requiere cerrar la aplicación. Los datos, proyectos y el lanzador se mantienen separados.

- Las marcas visuales y el puntero adicional se expresan en porcentajes del cuadro original y tiempos del video original; se recortan con el video y no se dibujan sobre introducción o cierre. El puntero se agrega sin quitar el grabado. Un «círculo» puede verse elíptico según sus dimensiones y la relación de aspecto. Aún no aparecen en la vista previa.

- La regla de pistas representa segundos del video original, no incluye introducción ni cierre y no aparece graduada cuando se desconoce la duración.

- El indicador del libreto solo muestra «Guardado» después de una actualización exitosa en la base; el reloj de locución usa la posición y duración informadas por Qt.

- Las superficies de los formularios de exportación definen fondo claro y texto oscuro explícitos, independientemente de la paleta del sistema; los controles deshabilitados conservan un color diferenciado de mayor contraste.

- El rediseño conserva PySide6, SQLite y los procesos existentes. El filtro de proyectos solo afecta su visualización; no se inventan estados de finalización de etapas.
- Las secciones de edición y exportación agrupan los controles existentes sin cambiar sus validaciones ni simular progreso o resultados.
- En edición la vista previa ocupa el ancho disponible del área de trabajo; el divisor vertical permite ajustar el espacio destinado a sus propiedades.
- Las pistas se ubican inmediatamente debajo de los controles de reproducción y antes de las propiedades; sus nombres se dibujan oscuros sobre un fondo claro explícito.

- Los fundidos opcionales afectan solo a la música, al principio y al final del video completo, incluidas introducción y cierre. Su duración predeterminada es cero y se limita a la mitad del resultado.

- Las indicaciones de uso del editor de sincronización se muestran como ayuda emergente sobre los controles; los avisos relativos al estado de la locución permanecen visibles.

- El resumen de pistas usa tiempos del video original, permite desplazar la posición y mover subtítulos o cortes completos con Shift y arrastre; no incluye introducción ni cierre. El movimiento valida la pista completa y los cortes contra la duración de voz disponible; la compatibilidad con subtítulos incluidos se valida al exportar. Si hay intervalos superpuestos se selecciona el primero. La música se dibuja durante el recorte sin representar sus repeticiones; los campos incompletos no se dibujan.

- Shift y arrastre cerca de un extremo ajusta ese extremo; el centro mueve el intervalo completo. Ambos usan las mismas validaciones y se aplican al soltar.


- Antes de exportar se comprueba la existencia de los medios activos y se informa cuáles faltan. Esta comprobación no valida que sean legibles ni reubica archivos; la exportación conserva sus propias validaciones.
- La búsqueda de archivos faltantes actualiza únicamente referencias guardadas, previa confirmación de que se trata del mismo archivo. No hay huellas para comprobar identidad; al cambiar el logo se modifica el perfil compartido. No se altera el contenido de los medios ni se recalculan los tiempos existentes.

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


- Las marcas de la vista previa usan posiciones del video original y modifican los mismos tiempos editables de recorte e intervalos; no alteran el archivo original.

- Introducción y cierre admiten texto opcional, imagen y video; la imagen precede al video, cuya duración completa se agrega. El audio de estos clips no se incorpora y los archivos externos deben permanecer accesibles.

- Seleccionar un archivo de introducción o cierre activa su pantalla; desactivar la casilla permite excluirla sin borrar la selección.

Las pantallas de introducción y cierre comparten color de fondo y fondo de texto.

La introducción reproduce la música de fondo cuando está configurada; la locución comienza después, con el desplazamiento definido en edición. Los datos antiguos del título adicional se conservan en el proyecto, pero no se exportan.
