# Pendientes

- Validar en escritorio real la consulta y restauración del historial de versiones; las copias, recuperación individual y duplicación trasladan el historial.

- Validar en escritorio y con locución real la navegación secuencial de subtítulos; incluida la velocidad de lectura orientativa.

- Validar con locución y videos reales los avisos y la navegación de revisión de subtítulos; incluida la velocidad de lectura orientativa.

- Validar en pantalla real la legibilidad del resumen de exportación y los mensajes cuando no exista un reproductor MP4 asociado.

- Validar en el escritorio real la apertura y reproducción de la vista previa final, incluidos audio, subtítulos seleccionables y limpieza de temporales. La preparación procesa el video completo y no es instantánea.

- Validar en escritorio real los estados de casillas y el contraste de las barras de desplazamiento y controles deslizantes.

- Revisar en escritorio real el contraste de los encabezados de tablas y la franja de subtítulos con el tema del sistema.

## Rediseño visual

- Validar Libreto y Locución rediseñados en escritorio real, con transcripción, síntesis, reproducción y distintas escalas de pantalla.

- Validar el contraste de formularios, ayudas y controles deshabilitados con el tema y escritorio reales del usuario; se probó exportación con una paleta oscura simulada.

- Completar las fases y la validación gráfica documentadas en `REDISENO_VISUAL.md`; se reorganizaron las seis etapas de manera inicial y se agregó una regla de tiempo. Quedan pendientes, entre otros, estados reales de navegación, resumen de exportación y comprobaciones en escritorio y resoluciones reales.
- Validar la legibilidad y alineación de la regla temporal con videos reales y diferentes escalas de escritorio.
- Validar en escritorio real el ancho y la distribución vertical de la vista previa de edición, especialmente en pantallas pequeñas.
- Validar el contraste y la ubicación de las pistas de edición en el escritorio real.

## Hoja de ruta acordada: mejoras para videotutoriales

Se implementarán y validarán por etapas, sin reemplazar los pendientes existentes. Se consultarán las decisiones de negocio y formatos que todavía no estén definidos.

1. Vista previa completa: la vista previa final se prepara temporalmente con el procesamiento de exportación; falta validar su reproducción en escritorio real. La vista de edición aún no muestra las marcas, la mezcla ni las pantallas de introducción y cierre.
2. Línea de tiempo: incorporado un resumen orientativo de pistas, navegación, desplazamiento y ajuste de extremos de subtítulos y cortes con Shift y arrastre. Faltan edición directa de otras pistas, representación de introducción y cierre, y validación visual en escritorio real, especialmente con intervalos cortos.

La ayuda emergente del editor de sincronización también requiere validación visual en escritorio real.
3. Proyectos portables que reúnan datos y archivos; definir formato y política de archivos.
4. Detección y revinculación de archivos faltantes: incorporadas la comprobación antes de exportar y la vista central para rutas guardadas. Falta validar el flujo en el escritorio con archivos reales; no se verifica automáticamente la identidad del archivo elegido.
5. Mezcla de audio: incorporados fundidos configurables de música en la exportación. Falta reducción automática durante la voz, vista previa de mezcla y validación audible con medios reales.
6. Plantillas por aplicación: colores, tipografías, voz, logo, introducción, cierre y exportación.
7. Flechas, recuadros, círculos y textos con tiempos de aparición y desaparición. Se incorporó una primera edición numérica y exportación de rectángulos y elipses; faltan selección visual de la zona, vista previa, flechas y textos, y validación con videos reales.
8. Zoom temporal sobre zonas de la imagen.

Se incorporó un puntero adicional estático con posición y tiempo configurables, sin alterar el grabado. Faltan vista previa, ubicación visual, movimiento y validación con videos reales.
9. Revisión guiada de subtítulos: incorporados navegación al inicio de la fila y avisos orientativos de duración, extensión y solapamiento; falta validación audible con medios reales.
10. Revisión previa a la exportación: archivos, locución, subtítulos y espacio disponible.
11. Historial de versiones del libreto: incorporadas versiones manuales y restauración; falta validación gráfica.
12. Capítulos para videos largos y exportación en varias resoluciones.
13. Biblioteca reutilizable de introducciones, cierres y música.

## Fase 1 por completar

- Validar visualmente y con archivos reales en Linux Mint; probar códecs y errores de Qt Multimedia.
- Progreso y cancelación de FFmpeg, limpieza segura de archivos parciales, control previo de espacio y generación de audio auxiliar.
- Miniaturas, listado con duración explícita, selector de pista de audio, modo oscuro y diseño adaptable.
- Completar estado de tareas y recuperación de operaciones multimedia interrumpidas; las copias diarias recuperan datos de proyectos pero no archivos multimedia ni tareas en curso.
- Confirmar política de administración de archivos generados y formato de intercambio/portabilidad de proyectos antes de implementarla.

## Fase 2 por completar y validar

- Validar una transcripción real en español con voz y una grabación del usuario. La calidad y los tiempos dependen del modelo y el audio.
- Mostrar progreso porcentual de descarga del modelo y errores de modelo local inexistente con indicaciones más específicas.
- Validar Ollama y OpenAI con un servidor, modelo y credenciales reales; las pruebas actuales simulan sus respuestas. Mejorar la cancelación de solicitudes a proveedores.
- Integrar las marcas de escenas y pausas con la futura línea de tiempo; la locución ya considera escenas y pausas explícitas.
- Ampliar opciones de diccionario, palabras personales y portabilidad del corrector ortográfico fuera de Linux.
- Revisar el manejo de cambios de video y preservar historial de transcripciones si se requiere.

## Fase 3 por completar y validar

- Validar reproducción audible de Edge TTS en el entorno del usuario. Una muestra genérica real con Elena generó un MP3 válido; es un proveedor experimental no oficial y deben revisarse sus condiciones para uso comercial.
- Agregar proveedores locales y opcionales pagos, selección de voces disponibles en tiempo real y configuración de pausa entre frases.
- Mejorar limpieza de temporales si un proceso se interrumpe durante la escritura y gestionar el tamaño de la caché.
- Incorporar al editor temporal los segmentos de audio y sus duraciones reales.

## Fase 4 por completar

- Validar la vista previa audiovisual y las nuevas marcas de corte en una sesión gráfica real, incluida la precisión de sincronización y el manejo de diferentes códecs.
- Congelar fotogramas en posiciones arbitrarias, cambiar velocidad, ajustes por escena y visualización de pistas. Ya pueden quitarse intervalos de espera que no atraviesen la locución ni subtítulos incluidos; también puede extenderse el último fotograma para que entre la voz.
- Mejorar la alineación palabra por palabra del libreto definitivo con la locución y validar los subtítulos en videos reales. Actualmente se transcribe la locución localmente, se muestra el texto activo debajo de la vista previa y se ajustan los tiempos al exportar.
- Ampliar el editor de estilos e incorporar gráficos, zoom y elementos de identidad visual. Los subtítulos permanentes ya permiten elegir tipografía, tamaño, color, fondo y posición.

## Fase 5 por completar

- Ampliar perfiles con colores, voz, pronunciaciones, subtítulos y exportación; agregar plantillas reutilizables y contacto. Ya se permite usar logo y marca de agua, y configurar pantallas de introducción y cierre por proyecto.
- Validar marca de agua con logos reales, transparencias y diferentes resoluciones en el entorno del usuario.
- Validar subtítulos permanentes y estilos con videos, idiomas y resoluciones reales; también están disponibles como pista seleccionable.
- Validar con los archivos reales del usuario la recuperación de la imagen de cierre y la extensión del último fotograma. Las pruebas sintéticas con extensión, cortes y música muestran el cierre. Validar el MP4 y la sincronización con distintos reproductores. Mejorar diagnóstico, gestión de espacio y recuperación ante interrupciones abruptas.
- Completar la exportación de escenas, elementos gráficos y otras operaciones pendientes de la fase 4.

## Fase 6

- Validar copias y recuperación con proyectos y rutas reales del usuario; las copias no incluyen medios ni tareas interrumpidas.
- Diseñar retención o limpieza de copias y cachés, con confirmación antes de eliminar archivos.
- Ampliar validaciones, pruebas de interfaz y fallos de disco o permisos; optimizar el paquete experimental Linux y validar su interfaz y reproducción en un escritorio real. Compatibilidad Windows no probada.
- Preparar un instalador/distribución final y revisar licencias de bibliotecas, modelos y proveedores. El paquete Linux actual es experimental y requiere dependencias del sistema.

- Validar el nuevo flujo por pestañas en el escritorio del usuario, con su grabación y una exportación completa.

- Validar audiblemente la mezcla en la vista previa final y los fundidos incorporados; falta la reducción automática de volumen y la mezcla en la vista de edición.

- Validar la instalación de producción, acceso del menú, reproducción y exportación en el escritorio real del usuario. La migración de medios existentes no está automatizada; el actualizador de la aplicación se probó en carpetas temporales.



- Validar con los medios reales del usuario la separación audible entre música de introducción y comienzo de la locución.
