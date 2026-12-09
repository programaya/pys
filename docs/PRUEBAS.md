# Pruebas

Ejecutar `python -m unittest discover -s tests -v`. Las pruebas crean medios sintéticos temporales mediante FFmpeg y verifican inspección, extracción, preservación del original y persistencia. La reproducción gráfica y el uso de una grabación real deben verificarse en una sesión de escritorio con PySide6 y códecs disponibles.

La prueba de regresión de importación ejecuta FFprobe y comprueba el guardado desde el hilo de la interfaz con un reproductor simulado. No verifica reproducción real.

Las pruebas de fase 2 simulan el motor y verifican segmentos, modo local, cancelación y persistencia separada. No se descargó ni ejecutó un modelo real; queda pendiente verificar la calidad de reconocimiento.

La prueba de interfaz con modelo local inexistente comprueba que Qt siga respondiendo y muestre el error del proceso sin alterar la transcripción. No valida la descarga ni reconocimiento real.

La prueba de decodificación usa `faster_whisper.audio.decode_audio` sobre un WAV sintético. También se verificó la ejecución local completa del proceso con el modelo tiny ya disponible y una señal sintética sin voz; esto no mide la calidad del reconocimiento de habla.

Las pruebas de libreto verifican marcas, estimación, persistencia, protección de marcas y diccionario Hunspell real cuando está disponible. Las solicitudes a Ollama y OpenAI se prueban mediante respuestas simuladas; no se conectó a los servicios reales.

La prueba del menú ortográfico abre el menú contextual de Qt y aplica una sugerencia del diccionario es_AR sobre una palabra. Se ejecuta con plataforma gráfica simulada.

Las pruebas de locución generan audio sintético con un proveedor simulado y verifican caché, pausas, regeneración, protección contra sobrescritura, persistencia e importación con FFprobe. No verifican la conexión real ni la calidad de Edge TTS o la salida audible del equipo.

Las pruebas de sincronización verifican recortes, validación y exportación SRT/VTT, persistencia y reapertura con reproductores simulados. La vista previa audiovisual no se ha validado visual ni auditivamente en una sesión gráfica real. Una muestra genérica de Edge TTS fue sintetizada y verificada con FFprobe como MP3; no se evaluó su calidad audible.

La exportación se prueba con videos y audio sintéticos reales, comprobando H.264, AAC, mov_text, duración, ausencia de ampliación, conservación de originales, rechazo de recortes de voz y cancelación con limpieza. Se comprueba también la ejecución desde el diálogo Qt con un proceso real. Falta validar el resultado con medios reales del usuario y reproductores externos.

Las pruebas de recuperación verifican copia consistente con SQLite abierto, no sobrescritura, rechazo de datos inválidos, recuperación independiente y copia diaria desde la ventana simulada. Se prueba que una extracción fallida no deje el destino parcial. No sustituyen una prueba manual con los medios del usuario.

Las pruebas de perfiles verifican asignación, renombrado, eliminación sin borrar logos, recuperación y exportación real con imagen sintética. Se inspeccionan píxeles del MP4 y se comprueba la convivencia con la pista de subtítulos. Falta validar logos y resoluciones reales del usuario.

Se probaron exportaciones reales sintéticas con pantallas, texto literal, subtítulos permanentes, marca de agua, duraciones y silencio inicial; las pruebas Qt de transcripción de la locución usan un motor simulado. Una muestra de voz real se transcribió con tiny local y produjo un error de reconocimiento («vos» por «voz»), por lo que requiere revisión. Se construyó un paquete Linux experimental y se ejecutaron desde él trabajadores de inspección, transcripción y exportación; la interfaz gráfica y la reproducción audible del paquete aún no se han verificado en un escritorio real.

Se verificó la extensión del último fotograma con una fuente que cambia de color después del recorte; la imagen exportada mantiene el color del fotograma congelado y no muestra el contenido posterior.

Las pruebas de cortes comprueban exportación real de varios fragmentos, la duración, el desplazamiento de locución y SRT, y el rechazo de cortes que crucen voz o subtítulos.

La navegación entre etapas cuenta con una prueba de persistencia del libreto al pasar a locución y al cambiar de proyecto (`test_workflow_tabs.py`).

Las pruebas de exportación comprueban con señales sintéticas la presencia de voz y música, repetición, subtítulos, cortes, marca de agua y errores de archivo faltante.

`test_deployment.py` comprueba el aislamiento de datos, las subcarpetas por proyecto y el instalador en directorios temporales, incluida la protección contra reemplazos.

El título inicial se verifica con una exportación sintética, comprobando su color, presencia y desaparición después de una introducción, además de la persistencia en Qt y el rechazo de duraciones inválidas. Falta validación visual con medios reales.

La exportación de imágenes y videos de introducción y cierre se prueba con medios sintéticos, incluidos música, cortes, subtítulos y marca de agua. Falta validarla con archivos reales y distintos códecs.

La interfaz se prueba seleccionando una imagen con la pantalla inicialmente desactivada y comprobando un fotograma del MP4 exportado.

Se verifica con medios sintéticos que la imagen de cierre aparezca tras extender el último fotograma, también con corte interno y música. Queda pendiente reproducir el fallo informado con los archivos y la instalación del usuario.

Se verifica la recuperación de una selección antigua con pantalla desactivada y que una desactivación explícita en la configuración nueva se respete.
