"""Proveedores opcionales de mejora de libreto; ninguna clave se almacena."""
from __future__ import annotations
import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod

INSTRUCTION = ('Mejorá la redacción del siguiente libreto en español de Argentina: corregí errores y eliminá muletillas sin inventar funciones ni datos. Conservá literalmente todas las marcas [ESCENA: ...] y [PAUSA: ...] y su orden. Devolvé solo el libreto corregido.\n\n')


class Provider(ABC):
    """Contrato para mejorar un texto, sin modificar el proyecto."""
    @abstractmethod
    def improve(self, text: str) -> str:
        """Devuelve una propuesta o lanza RuntimeError ante fallos."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Impide reenviar automáticamente texto o credenciales a otra dirección."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_json(url: str, payload: dict, headers: dict | None = None, *, local: bool = False) -> dict:
    """Envía JSON con tiempo límite; no registra contenido ni credenciales."""
    req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json', **(headers or {})}, method='POST')
    # Ollama apunta a loopback fijo; no pasar el texto por proxies configurados.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()) if local else urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(req, timeout=60) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'El proveedor devolvió HTTP {exc.code}. Verificá modelo, credenciales y configuración.') from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise RuntimeError(f'No se pudo consultar al proveedor: {type(exc).__name__}. Verificá conexión y disponibilidad.') from None


class OllamaProvider(Provider):
    """Usa un modelo Ollama en la computadora local, si está instalado y activo."""
    def __init__(self, model: str): self.model = model
    def improve(self, text: str) -> str:
        result = post_json('http://127.0.0.1:11434/api/generate', {'model': self.model, 'prompt': INSTRUCTION + text, 'stream': False}, local=True)
        try: return str(result['response']).strip()
        except (KeyError, TypeError): raise RuntimeError('Ollama devolvió una respuesta inválida.') from None


class OpenAIProvider(Provider):
    """Usa la API opcional de OpenAI; el texto sale del equipo y puede generar costos."""
    def __init__(self, model: str, key: str): self.model = model; self.key = key
    def improve(self, text: str) -> str:
        result = post_json('https://api.openai.com/v1/chat/completions', {'model': self.model, 'messages': [{'role': 'user', 'content': INSTRUCTION + text}]}, {'Authorization': 'Bearer ' + self.key})
        try: return result['choices'][0]['message']['content'].strip()
        except (KeyError, IndexError, TypeError, AttributeError): raise RuntimeError('OpenAI devolvió una respuesta inválida.') from None
