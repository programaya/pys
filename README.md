# ProgramaYa Studio

En Libreto, **Guardar versión** conserva una copia manual y **Ver versiones** permite consultarla o restaurarla. Antes de restaurar se guarda el texto actual si no está vacío. Las versiones se incluyen en la copia completa de la base, y se trasladan al recuperar o duplicar un proyecto; al eliminar el proyecto también se eliminan sus versiones.

La revisión de subtítulos ofrece botones **Anterior** y **Siguiente** para seleccionar la fila vecina y ubicar la vista previa. Al exportar un libreto TXT, elegí un archivo nuevo: los existentes se conservan.

En **Edición y subtítulos**, seleccioná una fila y usá **Ir al subtítulo seleccionado** para ubicar la vista previa; luego reproducí para escuchar la locución. Se indican superposiciones y se sugieren como referencia duraciones de 1 a 7 segundos y líneas de hasta 42 caracteres. También se muestra la velocidad aproximada de lectura y se avisa si supera 20 caracteres por segundo. Son avisos orientativos, no límites de exportación ni una corrección automática.

En Exportar, el resumen indica las opciones activas y advierte si se seleccionaron subtítulos sin haber cargado ninguno. Si el reproductor del sistema no se puede abrir, la aplicación lo informa.

En **Exportar**, pulsá **Preparar vista previa** para procesar las opciones actuales y abrir el resultado en el reproductor del sistema, sin elegir un destino. El procesamiento puede tardar tanto como una exportación y ocupa espacio temporal; repetilo después de cambiar opciones. Los archivos temporales se limpian al finalizar normalmente la aplicación. La vista previa no cambia el estado de exportación del proyecto.

Aplicación de escritorio local para preparar videotutoriales. Esta versión incluye importación, transcripción, locución, edición inicial y exportación; algunas funciones siguen en desarrollo. Consultar PENDIENTES.md para las funciones y validaciones pendientes.

La hoja de ruta acordada para las próximas mejoras está en PENDIENTES.md. Antes de exportar se enumeran los archivos seleccionados que no se encuentran.

El rediseño visual se realiza por etapas; su diagnóstico, avances y validaciones pendientes están en [REDISENO_VISUAL.md](REDISENO_VISUAL.md).

En Libreto, la transcripción y el texto definitivo se muestran en paneles ajustables; el indicador informa cuándo hay cambios pendientes y cuándo se guardaron. En Locución, la configuración está separada de la generación y la reproducción.

Los formularios de exportación usan fondo claro y texto oscuro también cuando el sistema utiliza un tema oscuro.

Las casillas muestran una marca blanca sobre azul cuando están activadas; las barras de desplazamiento y los controles deslizantes tienen un indicador de posición visible.

Edición muestra la vista previa a lo ancho del área de trabajo, con sincronización, cortes y subtítulos debajo en un panel ajustable; Exportar agrupa archivo, pantallas, música y subtítulos en secciones. Las funciones y validaciones existentes se mantienen.

En el editor de sincronización, un resumen muestra las pistas sobre el tiempo original del video. Hacé clic o arrastrá sobre ellas para cambiar la posición de reproducción; al hacer clic en un subtítulo o corte también se selecciona su fila para editarla. La música se representa durante el recorte y la duración de la voz aparece cuando el reproductor la informa. Los controles existentes permiten editar los tiempos; la representación es orientativa y aún requiere validación visual en escritorio.

Las pistas bajo la vista previa muestran dónde se ubican video, locución, música y subtítulos; la pista de cortes señala los intervalos que se quitarán. La línea vertical marca la posición actual. Dejá el mouse sobre las pistas para ver la ayuda de uso.

La regla situada sobre las pistas indica segundos del video original y ajusta la separación de marcas al ancho disponible.

En Edición, la pestaña **Marcas visuales** permite agregar rectángulos, círculos y un puntero nuevo al video exportado. Indicá inicio y fin en segundos del video original y posición y tamaño como porcentajes; la ayuda emergente enumera los colores admitidos. El puntero agregado no reemplaza al que pudiera estar grabado. Las marcas se ajustan a los cortes y aparecen en la exportación, pero todavía no se ven sobre la vista previa ni se dibujan con el mouse.

La franja debajo del video muestra el subtítulo activo en la posición actual; cuando no hay uno, lo indica con un mensaje. Ese mensaje es una ayuda de edición y no se exporta.

Para desplazar un subtítulo o corte sin cambiar su duración, mantené **Shift** y arrastralo en su pista. Se comprueban los tiempos y el orden de los intervalos de esa pista; si hay filas incompletas, completalas antes. Las demás comprobaciones de compatibilidad se realizan al exportar.

Para ajustar su duración, mantené **Shift** y arrastrá uno de los extremos del intervalo. En intervalos muy cortos puede resultar más cómodo editar los tiempos en la tabla.

En el editor de sincronización, dejá el mouse sobre la vista previa, la barra, las pistas o las tablas para consultar sus indicaciones.

En exportación podés configurar fundidos de entrada y salida para la música de fondo. El valor cero los desactiva; si el video es corto, cada fundido se limita a la mitad de su duración total.

En **1 · Importar**, elegí **Revisar archivos faltantes…** para localizar referencias guardadas que ya no estén disponibles, seleccioná una y buscá el mismo archivo en su nueva ubicación. Se incluyen video, locución, música, imágenes y videos de introducción o cierre, y logo del perfil. Confirmá que se trata del mismo archivo: la aplicación no puede comprobarlo; de otro modo podrían dejar de coincidir los tiempos y datos guardados. Cambiar el logo afecta a todos los proyectos que usan ese perfil. Los archivos no se copian ni se modifican. El flujo aún debe validarse en el escritorio con archivos reales.

## Linux Mint

Se requiere Python 3.11 o posterior, el módulo `venv`, FFmpeg y FFprobe disponibles en PATH, y conexión a Internet para descargar PySide6. No se instalan paquetes del sistema ni se usa sudo automáticamente. Si falta algún requisito, instalalo con las herramientas habituales de tu sistema.

```bash
scripts/install.sh
scripts/run.sh
```

La instalación crea `.venv` e instala PySide6 allí. Qt Multimedia puede necesitar códecs o componentes del sistema para reproducir determinados archivos. La descarga de un modelo de transcripción solo se permite después de una confirmación; el video se procesa localmente.

### Error del plugin gráfico xcb

Si al iniciar aparece que falta `libxcb-cursor.so.0` o `xcb-cursor0`, instalá la biblioteca del sistema en Linux Mint y volvé a ejecutar la aplicación:

```bash
sudo apt install libxcb-cursor0
scripts/run.sh
```

El instalador y el script de ejecución no usan `sudo` ni instalan paquetes del sistema automáticamente. Si se informa otra biblioteca faltante, revisá el nombre indicado antes de instalar su paquete.

## Uso

Creá un proyecto, seleccioná o arrastrá un video y usá los controles de reproducción. Los botones de extracción permiten elegir un archivo MKV para copiar el video sin recomprimir o un WAV para decodificar la primera pista de audio. No se sobrescribe ningún destino existente. La importación conserva una referencia al original: no lo muevas ni lo elimines. Los proyectos y registros se guardan en `$XDG_DATA_HOME/programaya-studio`, o `~/.local/share/programaya-studio` por defecto. Eliminar un proyecto elimina solo su registro.

## Transcripción y libreto

Abrí un proyecto y seleccioná **Transcripción y libreto**. Elegí un modelo: los más pequeños usan menos recursos pero pueden cometer más errores. Al iniciar, podés permitir la descarga (se informa su tamaño aproximado) o usar solo un modelo previamente descargado en la caché de Hugging Face. El audio se procesa en la computadora; no se envía a ese servicio. No se descargan modelos durante la instalación.

El resultado se muestra con sus tiempos y queda separado del libreto. Para editarlo, usá **Copiar transcripción al libreto** o escribí directamente. El libreto se guarda automáticamente y puede importarse y exportarse como TXT UTF-8. La duración estimada usa 130 palabras por minuto. En videos sin audio podés cargar el libreto manualmente. La barra muestra actividad durante la preparación y descarga; el porcentaje aparece cuando se reconocen segmentos. La descarga no muestra un porcentaje. Cancelar interrumpe el proceso de transcripción.

### Escenas, pausas y ortografía

En el editor del libreto, usá **Agregar escena** y **Agregar pausa** en la posición del cursor. Se insertan marcas editables como `[ESCENA: Inicio]` y `[PAUSA: 2 s]`; la duración estimada incluye las pausas. Las marcas se guardan en el proyecto y también aparecen al exportar TXT. Por ahora sirven para organizar el libreto; todavía no generan audio ni modifican el video.

La revisión ortográfica utiliza Hunspell y el diccionario `es_AR` instalados en el sistema. Las palabras no reconocidas se subrayan; hacé clic derecho para ver sugerencias. Los nombres propios y términos técnicos pueden marcarse aunque sean correctos. Si falta la biblioteca o el diccionario, el editor lo indica y permite seguir escribiendo.

### Mejorar el libreto

**Mejorar libreto…** ofrece copiar instrucciones para usar con ChatGPT u otra herramienta, consultar Ollama en este equipo o usar la API de OpenAI. Para Ollama se necesita un servidor activo y un modelo local instalado; comprobá que el modelo no use servicios en la nube. Para OpenAI necesitás indicar un modelo habilitado y una clave API; esta se conserva solo durante la solicitud. La aplicación pide confirmación antes de enviar el libreto y advierte que OpenAI puede generar costos. ChatGPT Plus no incluye necesariamente acceso a la API.

Revisá y editá la propuesta antes de aplicarla: el sistema no puede garantizar que una IA no agregue información incorrecta. Las marcas de escena y pausa deben conservarse. Los proveedores requieren configuración externa y su funcionamiento depende del servicio elegido.

## Locución

Abrí un proyecto y seleccioná **Locución**. Podés importar una locución externa o elegir Edge TTS experimental, voz, velocidad, tono, volumen y pausa entre párrafos. La voz predeterminada es Elena (`es-AR-ElenaNeural`). La muestra usa un texto genérico; la generación completa utiliza el libreto y respeta las marcas de pausa. Para regenerar una escena, elegila y pulsá **Regenerar escena**; escuchá el resultado y después generá la locución completa para incorporarla. Los fragmentos generados se guardan en caché para evitar solicitudes repetidas.

Edge TTS requiere Internet, envía texto al proveedor y no es una integración oficial ni un servicio garantizado. La aplicación pide confirmación antes de cada generación. Revisá sus condiciones y licencias antes de cualquier uso comercial. La disponibilidad y la calidad de las voces pueden variar. La locución completa y la caché se guardan en `programaya-studio/narration` dentro del directorio de datos del usuario; los audios externos se referencian por ruta y no se copian. Podés reproducir y exportar el audio asociado desde el diálogo. Cambiar el libreto no modifica la locución existente y se muestra una advertencia.

Se verificó la generación real de una muestra genérica con Elena; la reproducción audible todavía debe validarse en tu entorno. Las pausas entre frases, otros proveedores, alineación temporal y video final quedan pendientes.

## Edición y sincronización inicial

En **Edición y sincronización**, mové el cursor de la vista previa y usá **Fijar inicio aquí** y **Fijar fin aquí** para delimitar el video. Para quitar un intervalo, ubicá su inicio y pulsá **Inicio de corte aquí**; después ubicá su fin y pulsá **Fin de corte aquí**. Para modificar otro intervalo, seleccionalo en la tabla. La barra muestra las marcas en verde (inicio), rojo (fin) y naranja (intervalos); los tiempos también pueden editarse manualmente. Podés fijar el inicio y el fin del recorte, marcar intervalos de espera para quitar y colocar la locución en un instante del video original. La vista previa silencia el audio original y reproduce el video y la locución aproximadamente sincronizados. Se informa si el recorte omitiría parte de la locución o si falta tiempo al final: revisalo antes de continuar.

Los subtítulos pueden cargarse manualmente o generarse con **Generar desde locución**, que transcribe localmente el audio nuevo y sitúa los segmentos según la posición de la voz. Elegí un modelo ya descargado o confirmá su descarga. El reconocimiento puede equivocarse: compará y corregí tanto el texto como los tiempos; no se alinea automáticamente el libreto definitivo palabra por palabra. El subtítulo activo se muestra debajo de la vista previa. También se pueden exportar SRT o VTT con tiempos del video original. Al exportar el MP4, los tiempos se ajustan al recorte. Podés marcar intervalos internos para quitar esperas: cargá su inicio y fin en segundos del video original. Los intervalos deben estar ordenados y no superponerse; la exportación rechaza los que atraviesen la locución o un subtítulo incluido. Todavía faltan gráficos y ajustes de velocidad.

## Exportar MP4

Desde el proyecto abrí **Exportar MP4**, elegí un destino nuevo, resolución, calidad y fotogramas por segundo. El video usa H.264 y AAC; la locución reemplaza el audio original. Podés elegir subtítulos como pista seleccionable o permanentes sobre la imagen; para estos últimos hay opciones de tipografía, tamaño, color, fondo y posición. Los tiempos se ajustan al recorte y a los intervalos eliminados. La exportación muestra progreso y puede cancelarse.

Configurá primero el recorte y la posición de voz en **Edición y sincronización**. Si la locución no entra completa en el recorte, la aplicación impedirá exportar para evitar cortar palabras, salvo que actives **Extender el último fotograma**; esa opción congela la imagen al final del recorte hasta que termine la voz. Los archivos de origen nunca se sobrescriben. La resolución «Hasta Full HD» conserva la proporción y no amplía el video. El resultado se verifica con FFprobe y se puede abrir desde la aplicación.

Podés activar pantallas de introducción y cierre con texto opcional, una imagen, un video o ambos. Al elegir un archivo se activa automáticamente la pantalla correspondiente. Si elegís imagen y video, primero se muestra la imagen durante el tiempo configurado y luego el video completo; el texto aparece sobre ambos. Los clips se incorporan sin su audio y se ajustan a la imagen de salida conservando proporciones. Los archivos deben permanecer accesibles. La vista previa de edición no muestra estas pantallas. La configuración se guarda al iniciar la exportación. La locución y los subtítulos seleccionables se desplazan para mantener su posición después de la introducción. Las pantallas usan un diseño fijo y aún no son plantillas reutilizables. Revisá la vista previa y el MP4 generado antes de compartirlo.

## Perfiles y marca de agua

Abrí **Perfiles de aplicaciones** desde la pantalla principal y creá un perfil con el nombre de la aplicación, un logo y sus opciones de posición, tamaño y opacidad. Con un proyecto seleccionado, usá **Asignar al proyecto**. Si el proyecto ya tiene el mismo nombre de aplicación, el perfil se detecta automáticamente.

En **Exportar MP4**, activá **Incluir logo del perfil como marca de agua**. El logo se incluye en la imagen del video y mantiene su proporción. La aplicación usa el archivo en su ubicación original: no lo mueve ni lo copia. Si lo movés o eliminás, tendrás que actualizar el perfil. Renombrar un perfil actualiza los proyectos asociados; eliminarlo conserva el logo y el nombre de aplicación de esos proyectos.

Los perfiles actualmente guardan solo la configuración del logo. Los colores, la voz predeterminada, introducción, cierre y otras preferencias están pendientes.

## Copias, recuperación y diagnóstico

Al abrir la aplicación se crea, si todavía no existe, una copia SQLite del día en `programaya-studio/backups` dentro del directorio de datos del usuario. Las copias se crean en segundo plano y no se eliminan automáticamente; revisá su espacio periódicamente. El botón **Crear copia de seguridad** permite guardar otra copia en un archivo nuevo.

Para recuperar, usá **Recuperar proyecto**, elegí una copia y seleccioná el proyecto. Se crea un proyecto nuevo con la información guardada; los proyectos actuales no se reemplazan. La copia contiene libretos, perfiles, metadatos y referencias, pero **no incluye los videos, audios ni imágenes**. Al recuperar un proyecto se recupera su perfil si no existe ya uno con el mismo nombre; un perfil existente se conserva. Si esos archivos se movieron o eliminaron, deberás volver a ubicarlos. Conservá las copias en un lugar protegido porque contienen información del proyecto.

El botón **Diagnóstico** muestra versiones instaladas, FFmpeg, FFprobe, diccionario y espacio libre. No envía datos ni verifica servicios externos. **Registros** permite consultar el archivo de diagnóstico de la aplicación.

## Paquete experimental para Linux

Para construir una carpeta ejecutable en Linux, instalá primero la herramienta opcional en el entorno virtual y ejecutá:

```bash
.venv/bin/python -m pip install -r requirements-build.txt
scripts/build-linux.sh
```

El script crea una carpeta nueva bajo `dist/` y muestra la ruta del ejecutable `ProgramaYaStudio`; no elimina compilaciones anteriores ni instala paquetes del sistema. La carpeta completa debe permanecer junta. El paquete sigue requiriendo FFmpeg, FFprobe, bibliotecas gráficas y los modelos Whisper disponibles en el equipo. Es una compilación experimental para Linux, no un instalador ni una distribución validada para otros equipos o Windows.

Para ejecutar las pruebas: `.venv/bin/python -m unittest discover -s tests -v`.

## Flujo por etapas

La ventana principal organiza el trabajo en las pestañas **Importar**, **Separar audio** (opcional), **Libreto**, **Locución**, **Edición y subtítulos** y **Exportar**. Seleccioná un proyecto y avanzá o volvé entre etapas según lo necesites. El libreto y la sincronización se guardan al cambiar de pestaña. Si hay una operación en curso, cancelala o esperá a que termine antes de cambiar de etapa. Las opciones de exportación se desplazan verticalmente.

## Música de fondo

En **6 · Exportar**, elegí un archivo en **Música de fondo** y ajustá su volumen (20 % por defecto). La música comienza con el video final, incluidas la introducción y el cierre, y se repite si es más corta. La locución comienza después de la introducción, respetando su posición configurada en Edición. Usá **Quitar** para exportar sin música. La vista previa de edición no reproduce esta mezcla; revisá el MP4 exportado. El archivo se usa desde su ubicación original, por lo que debe permanecer accesible.

## Producción separada de pruebas

En este equipo, `~/Proyectos/pys` es la carpeta de desarrollo y demo; desde allí se ejecuta `scripts/run.sh`. La instalación de producción está en `~/ProgramaYaStudio`. Para instalar una compilación independiente en la cuenta de Linux, construí primero el paquete experimental con `scripts/build-linux.sh`; el comando muestra la ruta de la carpeta `dist/ProgramaYaStudio`. Luego ejecutá:

```bash
scripts/install-production.sh /ruta/a/dist/ProgramaYaStudio
```

La instalación por defecto utiliza `~/ProgramaYaStudio` y crea un acceso **ProgramaYa Studio** en el menú de aplicaciones del usuario. Opcionalmente se puede pasar otra carpeta de destino como segundo argumento. El instalador no reemplaza una carpeta ni un acceso ya existentes. Requiere FFmpeg, FFprobe y las bibliotecas gráficas del sistema; el paquete es experimental y debe validarse en el escritorio de destino.

Para actualizar una instalación existente, cerrá la aplicación y ejecutá `bash scripts/update-production.sh /ruta/al/paquete ~/ProgramaYaStudio`. El actualizador prepara la copia nueva y conserva la aplicación anterior en una carpeta `aplicacion-anterior-*`; no modifica `datos`, `proyectos` ni el acceso al menú.

Dentro de `~/ProgramaYaStudio`, `aplicacion/` contiene el programa, `datos/` la base y las copias, y `proyectos/` las carpetas de los proyectos. Al crear un proyecto se genera una carpeta con su ID, por ejemplo `proyecto-000001/`, con `materiales/`, `audio/`, `subtitulos/` y `videos-terminados/`. En **Importar**, el botón **Abrir carpeta del proyecto** permite encontrarlas. Las locuciones generadas se guardan en `audio/`; la extracción, la exportación del libreto, los subtítulos y el MP4 sugieren su carpeta correspondiente, pero se puede elegir otra.

Los videos, locuciones y música importados siguen referenciando su ubicación original: no se copian automáticamente. Para reunirlos en la carpeta del proyecto, copialos a `materiales/` antes de importarlos. Los proyectos existentes de pruebas permanecen en la base anterior y no se migran automáticamente; la recuperación desde una copia permite traer sus registros, pero los medios deben seguir accesibles. Las copias SQLite no incluyen esos medios ni las carpetas de proyecto.

### Preparar el código para GitHub

El archivo `.gitignore` excluye el entorno virtual, bases, medios comunes, compilaciones y archivos de entorno. Revisá siempre los archivos antes de incluirlos: la exclusión no detecta todas las claves ni todos los formatos. Para crear un repositorio local y subirlo después de crear uno privado o público en GitHub:

```bash
git init -b main
git status --short
git add .
git status --short
git commit -m "Versión inicial de ProgramaYa Studio"
git remote add origin URL_DEL_REPOSITORIO
git push -u origin main
```

No incluyas videos privados, claves o datos de proyectos. La creación del repositorio remoto y su visibilidad quedan a elección del usuario.



En **Introducción y cierre**, elegí el color de fondo común y, opcionalmente, un fondo sólido para el texto; **Sin fondo** elimina el recuadro. El fondo común también rellena los márgenes de imágenes o videos de pantalla. Para cambiar el texto de la pantalla inicial usá **Texto de la pantalla de introducción**. Los colores se guardan al iniciar la vista previa o exportación.
