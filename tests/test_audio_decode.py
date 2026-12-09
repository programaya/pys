"""Comprueba la compatibilidad real de faster-whisper con PyAV."""
import subprocess
import tempfile
import unittest
from pathlib import Path


class AudioDecodeTest(unittest.TestCase):
    def test_faster_whisper_decodes_audio(self):
        """Decodifica una señal WAV sin cargar ni descargar modelos."""
        from faster_whisper.audio import decode_audio
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'signal.wav'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.2', '-ar', '16000', str(path)], check=True)
            samples = decode_audio(str(path), sampling_rate=16000)
            self.assertGreater(len(samples), 0)
