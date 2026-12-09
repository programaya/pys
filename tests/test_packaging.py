"""Comprueba despacho de trabajadores y entorno para paquetes congelados."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.utils.system import system_environment
from app.utils.workers import worker_command


class PackagingTest(unittest.TestCase):
    def test_worker_commands_in_source_and_bundle(self):
        with patch.object(sys, 'frozen', False, create=True):
            program, args = worker_command('tts'); self.assertEqual(program, sys.executable); self.assertEqual(args, ['-m', 'app.services.tts.worker'])
        with patch.object(sys, 'frozen', True, create=True):
            program, args = worker_command('transcription', 'audio', 'tiny', 'local'); self.assertEqual(args, ['--worker=transcription', 'audio', 'tiny', 'local'])
        with self.assertRaises(ValueError): worker_command('desconocido')

    def test_restores_system_library_search_for_frozen_ffmpeg(self):
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'platform', 'linux'), patch.dict(os.environ, {'LD_LIBRARY_PATH': '/bundled', 'LD_LIBRARY_PATH_ORIG': '/original'}):
            self.assertEqual(system_environment()['LD_LIBRARY_PATH'], '/original')

    def test_entrypoint_dispatches_audio_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp)/'audio.wav'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=0.2',str(audio)],check=True)
            import json
            job = json.dumps({'type':'probe','path':str(audio)})
            result = subprocess.run([sys.executable,'main.py','--worker=tts'], input=job, capture_output=True, text=True, check=True)
            self.assertIn('PROGRAMAYA_TTS:', result.stdout)
            self.assertIn('"duration"', result.stdout)
