"""Pruebas de persistencia, consentimiento y cancelación de transcripción."""
import sys
import tempfile
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch
from app.store import Store
from app.services.transcription.whisper import transcribe, Cancelled


class TranscriptionTest(unittest.TestCase):
    def test_script_and_transcript_are_independent_and_duplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'db')
            ident = store.create('Prueba')
            segments = [{'start': 0.0, 'end': 1.0, 'text': 'Hola'}]
            store.update(ident, transcript=segments, script='Texto editado')
            duplicate = store.duplicate(store.get(ident))
            store.update(ident, script='Otro texto')
            self.assertIn('Hola', store.get(ident)['transcript'])
            self.assertEqual(store.get(duplicate)['script'], 'Texto editado')
            store.db.close()

    def test_local_only_and_segments(self):
        calls = []
        class Model:
            def __init__(self, name, **kwargs): calls.append(kwargs)
            def transcribe(self, *args, **kwargs):
                return iter([SimpleNamespace(start=0, end=1, text=' Hola ')]), SimpleNamespace(duration=2)
        progress = []
        with patch.dict(sys.modules, {'faster_whisper': SimpleNamespace(WhisperModel=Model)}):
            result = transcribe(Path('video.mkv'), 'tiny', False, Event(), progress.append)
        self.assertTrue(calls[0]['local_files_only'])
        self.assertEqual(result, [{'start': 0, 'end': 1, 'text': 'Hola'}])
        self.assertEqual(progress, [50])

    def test_cancel_before_loading(self):
        event = Event(); event.set()
        with patch.dict(sys.modules, {'faster_whisper': SimpleNamespace(WhisperModel=None)}):
            with self.assertRaises(Cancelled): transcribe(Path('x'), 'tiny', False, event, lambda x: None)
