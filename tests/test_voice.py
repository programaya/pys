"""Pruebas sin red para caché, escenas, pausas y asociación de locución."""
import json
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from app.services.tts.core import TTSProvider, chunks, render, scenes, script_hash
from app.store import Store


class FakeProvider(TTSProvider):
    """Produce audio sintético; cuenta solicitudes para verificar la caché."""
    def __init__(self): self.calls = []
    def synthesize(self, text, destination, voice, rate, pitch, volume):
        self.calls.append(text)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.2', '-f', 'mp3', '-y', str(destination)], check=True)


class VoiceTest(unittest.TestCase):
    def test_render_cache_pause_and_never_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); provider = FakeProvider(); progress = []
            script = '[ESCENA: Inicio]\nHola. [PAUSA: 1 s] Seguimos.'
            self.assertEqual(scenes(script)[0][0], 'Inicio')
            self.assertEqual(chunks(scenes(script)[0][1], 0)[1], ('pause', 1.0))
            args = (script, root / 'cache', root / 'one.wav', 'es-AR-ElenaNeural', -10, 0, 0, .3, lambda n, total: progress.append((n, total)))
            render(*args, provider=provider)
            self.assertEqual(len(provider.calls), 2)
            with wave.open(str(root / 'one.wav'), 'rb') as wav: self.assertGreater(wav.getnframes() / wav.getframerate(), 1.3)
            self.assertEqual(progress[-1], (3, 3))
            render(script, root / 'cache', root / 'two.wav', 'es-AR-ElenaNeural', -10, 0, 0, .3, lambda *_: None, provider=provider)
            self.assertEqual(len(provider.calls), 2)
            with self.assertRaises(FileExistsError): render(*args, provider=provider)
            render(script, root / 'cache', root / 'three.wav', 'es-AR-ElenaNeural', -10, 0, 0, .3, lambda *_: None, provider=provider, force=True)
            self.assertEqual(len(provider.calls), 4)

    def test_project_persists_narration_and_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'db'); ident = store.create('Tutorial'); value = {'path': '/audio.wav', 'script_hash': script_hash('hola')}
            store.update(ident, narration=value); copy = store.duplicate(store.get(ident))
            self.assertEqual(json.loads(store.get(copy)['narration']), value)
            store.db.close()

    def test_invalid_marker_rejected(self):
        with self.assertRaises(ValueError): chunks('Hola [PAUSA: incorrecta]', .3)
