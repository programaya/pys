# Pendientes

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

- Incorporar una vista previa de la mezcla de locución y música y opciones de fundido o reducción automática de volumen.

- Validar la instalación de producción, acceso del menú, reproducción y exportación en el escritorio real del usuario. La migración de medios existentes y la actualización de instalaciones existentes no están automatizadas.

- Validar visualmente el título inicial en videos y resoluciones reales del usuario. La vista previa de edición todavía no lo muestra.
