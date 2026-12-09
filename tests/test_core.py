"""Pruebas de integración local con medios sintéticos y SQLite."""
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from app.store import Store
from app.services.media import probe, separate


class CoreTest(unittest.TestCase):
    def test_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'db.sqlite3')
            ident = store.create('Tutorial', 'Gessi')
            store.update(ident, status='Video importado')
            copy = store.duplicate(store.list()[0])
            self.assertEqual(len(store.list()), 2)
            store.delete(copy)
            self.assertEqual(store.list()[0]['status'], 'Video importado')
            store.db.close()

    def test_extraction_error_leaves_no_output(self):
        """Un fallo de FFmpeg no deja un archivo parcial en el destino."""
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'input.mkv'; source.write_bytes(b'original')
            destination = Path(tmp) / 'output.wav'
            def fail(args, **kwargs):
                Path(args[-1]).write_bytes(b'partial')
                return SimpleNamespace(returncode=1, stderr='fallo simulado')
            with patch('app.services.media.subprocess.run', side_effect=fail):
                with self.assertRaises(RuntimeError): separate(source, destination, True)
            self.assertFalse(destination.exists()); self.assertEqual(source.read_bytes(), b'original')
            self.assertEqual(list(Path(tmp).glob('.programaya-extraer-*')), [])

    def test_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'original.mkv'; video = Path(tmp) / 'video.mkv'; audio = Path(tmp) / 'audio.wav'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=size=64x64:rate=10:duration=1', '-f', 'lavfi', '-i', 'sine=duration=1', '-c:v', 'mpeg4', '-c:a', 'pcm_s16le', str(source)], check=True)
            before = source.read_bytes()
            self.assertEqual(len([s for s in probe(source)['streams'] if s['codec_type'] == 'audio']), 1)
            separate(source, video, False); separate(source, audio, True)
            self.assertEqual(source.read_bytes(), before)
            self.assertFalse(any(s['codec_type'] == 'audio' for s in probe(video)['streams']))
            with self.assertRaises(ValueError): separate(source, video, False)
            result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name', '-of', 'default=nw=1', str(audio)], capture_output=True, text=True, check=True)
            self.assertIn('pcm_s16le', result.stdout)

if __name__ == '__main__': unittest.main()
