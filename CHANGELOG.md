# Historial

- Agrega versiones manuales consultables del libreto, con conservación previa al restaurar y traslado al duplicar o recuperar proyectos.

La revisión de subtítulos calcula caracteres por segundo y señala como orientación velocidades superiores a 20.

- Agrega navegación secuencial de subtítulos y evita sobrescribir archivos existentes al exportar libretos TXT.

- Agrega navegación al inicio del subtítulo seleccionado y avisos orientativos de duración, longitud y superposición.

- Agrega resumen de opciones activas y advertencia por subtítulos ausentes; informa si falla la apertura del reproductor del sistema.

- Agrega preparación de una vista previa temporal del resultado final sin elegir un nombre ni registrar una exportación definitiva.

## Sin publicar

- Mejora el contraste de casillas, barras de desplazamiento y controles deslizantes; pendiente revisión en escritorio real.

- Mejora el contraste de los encabezados de tablas e identifica la franja de subtítulos cuando no hay texto activo; pendiente revisión visual en escritorio real.

- Agrega un actualizador de producción que conserva la aplicación anterior y mantiene intactos los datos, proyectos y lanzador.

- Incorpora marcas temporales rectangulares, elípticas y un puntero adicional, configurados numéricamente y aplicados al exportar, con ajuste a recortes. Pendientes vista previa, selección visual y validación con medios reales.

- Agrega una regla graduada en segundos del video original sobre las pistas de edición; pendiente validación visual en escritorio real.

- Reorganiza Libreto en paneles de transcripción y edición con estado real de guardado; reorganiza Locución en configuración, generación y reproducción con reloj. Pendiente validación en escritorio real.

- Corrige el contraste del formulario de exportación con temas oscuros y mejora la legibilidad de controles deshabilitados y ayudas emergentes.

- Ubica las pistas debajo de la vista previa y antes de las propiedades, mejora el contraste de sus nombres y amplía su ayuda contextual.

- Amplía la vista previa de edición al ancho disponible y ubica sus propiedades debajo, con un divisor vertical ajustable.

- Reorganiza extracción, locución, edición y exportación en secciones y paneles; conserva los controles y procesos existentes. Pendiente validación visual de las seis etapas en escritorio real.

- Inicia el rediseño visual: paleta compartida, buscador y panel plegable de proyectos, menús, navegación inferior, dos columnas en importación y ajustes iniciales del libreto. Pendiente completar y validar visualmente el rediseño.

- Agrega fundidos configurables de entrada y salida para la música de fondo en la exportación; pendiente validación audible con medios reales.

- Permite ajustar los extremos de subtítulos y cortes con Shift y arrastre; pendiente validar su precisión en escritorio real.

- Traslada las indicaciones de uso del editor de sincronización a ayudas emergentes sobre los controles, para liberar espacio en pantalla.

- Permite desplazar subtítulos y cortes con Shift y arrastre, conservando su duración y validando los tiempos. Pendiente validar la interacción en escritorio real.

- Permite seleccionar desde las pistas una fila de subtítulo o corte para editarla; pendiente validar el flujo en escritorio real.

- Permite mover la posición de reproducción haciendo clic o arrastrando sobre el resumen de pistas. Pendiente validar la interacción con video real en escritorio.

- Agrega un resumen visual orientativo de pistas en el editor temporal; la edición directa y la validación en escritorio real siguen pendientes.

- Agregada una muestra orientativa del texto y color del título en el formulario de exportación; no representa todavía el video final.

- Agregada una vista para localizar y volver a vincular rutas de medios faltantes, con aviso sobre la identidad del archivo y el alcance compartido del logo. Pendiente validación en escritorio real.

- Registrada la hoja de ruta acordada y agregada la detección de medios activos faltantes antes de exportar. La revinculación centralizada queda pendiente.

- Recupera las imágenes y videos guardados con pantallas desactivadas por versiones anteriores, activando la pantalla al abrir las opciones de exportación.

- Añade pruebas de imagen de cierre después de extender el último fotograma, también con cortes y música; pendiente reproducir el fallo informado con archivos reales.

- Corrige la omisión de archivos seleccionados cuando no se había activado la pantalla: elegir imagen o video activa la introducción o el cierre.

- Permite agregar una imagen y/o un video sin audio a la introducción y al cierre, con texto opcional. Validado con medios sintéticos; pendiente probar con archivos reales.

- Agrega marcas de inicio, fin e intervalos a la barra de vista previa y controles para fijarlas desde la posición actual; pendiente validación gráfica con video real.

- Permite quitar intervalos de espera, con validación de locución y subtítulos y ajuste de tiempos al exportar.

- Permite extender el último fotograma del recorte para acomodar la locución sin cortarla.

- Agrega subtítulos generados desde la locución y vista previa textual; permite subtítulos permanentes con estilo y pantallas de introducción y cierre por proyecto.
- Prepara una compilación experimental de Linux y habilita los procesos auxiliares en la aplicación empaquetada.

- Añade perfiles de aplicaciones con logo y marca de agua opcional en el MP4; permite seleccionar posición, tamaño y opacidad y recuperar perfiles con proyectos.

- Agrega copia diaria y manual de la base, recuperación no destructiva por proyecto y diagnóstico local; evita archivos parciales al fallar la extracción.

- Agrega exportación MP4 H.264/AAC con recorte, locución, progreso real, cancelación y subtítulos seleccionables; verifica pistas y duración con FFprobe.

- Agrega una primera vista de sincronización con recorte de vista previa, desplazamiento de locución y subtítulos manuales exportables a SRT/VTT.
- Verifica la generación real de una muestra genérica de Edge TTS con la voz Elena.

- Agrega importación y reproducción de locución, generación experimental mediante Edge TTS, caché de fragmentos, pausas, regeneración de escena y exportación de audio. Pendiente validar el proveedor real.

- Corrige la apertura del menú contextual de ortografía y permite aplicar sugerencias con PySide6.

- Agrega marcas editables de escenas y pausas, estimación de duración con pausas, corrector local es_AR y propuestas de mejora manual, Ollama u OpenAI con confirmación y revisión.

- Corrige la incompatibilidad de faster-whisper 1.2.1 con PyAV 19 fijando PyAV 18.1.1 y agrega una prueba real de decodificación de audio.

- Aísla la transcripción en un proceso cancelable y muestra actividad durante carga y descarga para evitar que la interfaz aparente quedar detenida en 0 %.

- Añade edición y guardado de libreto y transcripción local en segundo plano mediante faster-whisper, con consentimiento de descarga. Pendiente de validación con un modelo real.

- Corrige el guardado de importaciones al procesar los resultados en el hilo gráfico y muestra errores de guardado.

- Detecta bibliotecas faltantes del plugin Qt xcb antes de iniciar y documenta la instalación de libxcb-cursor0 en Linux Mint.

## 0.1.0 — 2026-12-08

Base inicial de proyectos SQLite, inspección con FFprobe, reproducción Qt y extracción mediante FFmpeg. La fase 1 permanece incompleta; ver PENDIENTES.md y docs/PRUEBAS.md para el alcance comprobado.

- Interfaz principal organizada en seis pestañas, con separación de audio opcional y herramientas integradas; actualización visual y protección de operaciones en curso al cambiar de etapa.

- Música de fondo opcional en la exportación MP4, con volumen por proyecto y repetición automática de pistas cortas.

- Instalación de usuario para Linux con acceso al menú, datos de producción separados y carpetas de materiales y resultados por proyecto. Se preparó la exclusión de archivos locales para Git.

- Agrega título superpuesto al comienzo del video con texto, color y duración configurables por proyecto.

Se agregaron colores configurables para las pantallas y los fondos de texto de introducción, cierre y título; se aclaró cuándo aparece cada texto.

- Se retiró el título adicional superpuesto; se conservan los datos anteriores. La locución normaliza sus marcas de tiempo antes de retrasarse hasta después de la introducción. La música continúa durante la introducción.
