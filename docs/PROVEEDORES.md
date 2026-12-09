# Proveedores

La mejora manual no envía datos. Ollama puede consultarse opcionalmente en 127.0.0.1 y OpenAI a través de Internet, con confirmación explícita. Las claves se mantienen en memoria durante la solicitud y no se guardan. Los proveedores todavía requieren validación real con un servidor o credenciales del usuario. Antes de integrar cualquier proveedor se comprobarán disponibilidad, condiciones, licencias, costos, consentimiento y manejo seguro de credenciales. Edge TTS es experimental y no debe presentarse como servicio oficial garantizado. ChatGPT Plus no implica créditos de API. Los modelos locales se descargarán solo con confirmación y mostrando el tamaño aproximado.

## Edge TTS experimental

El paquete [edge-tts](https://github.com/rany2/edge-tts) accede a un servicio en línea de voz de Microsoft Edge mediante una integración no oficial. No se garantiza disponibilidad, condiciones de uso comercial ni continuidad. [Microsoft lista Elena y Tomás en español de Argentina](https://learn.microsoft.com/es-es/azure/ai-services/speech-service/language-support?tabs=tts); esa lista no garantiza disponibilidad mediante la integración experimental. El texto se envía solo después de confirmación. Se verificó una muestra genérica mediante el paquete instalado y FFprobe; la calidad audible y la generación real dentro de la aplicación deben validarse en el equipo del usuario.
