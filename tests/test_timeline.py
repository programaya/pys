"""Pruebas de reglas de recorte, subtítulos y persistencia del editor."""
import json
import tempfile
import unittest
from pathlib import Path
from app.services.synchronization.timeline import export_subtitles, subtitle_text, validate_clip, validate_cues
from app.store import Store


class TimelineTest(unittest.TestCase):
    def test_time_validation(self):
        validate_clip(1, 10, 10)
        with self.assertRaises(ValueError): validate_clip(1, 11, 10)
        with self.assertRaises(ValueError): validate_clip(2, 2, 10)
        cues = [{'start': '0.5', 'end': '1.25', 'text': 'Hola'}, {'start': '1.25', 'end': '2', 'text': 'Mundo'}]
        self.assertIn('00:00:00,500 --> 00:00:01,250', subtitle_text(cues, 3))
        self.assertIn('WEBVTT\n', subtitle_text(cues, 3, True))
        self.assertIn('00:00:01.250 --> 00:00:02.000', subtitle_text(cues, 3, True))
        cues[1]['start'] = '1.20'
        with self.assertRaises(ValueError): validate_cues(cues, 3)

    def test_export_no_overwrite_and_project_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'subs.srt'; cue = [{'start': 0, 'end': 1, 'text': 'Hola'}]
            export_subtitles(path, cue, 2)
            with self.assertRaises(FileExistsError): export_subtitles(path, cue, 2)
            store = Store(Path(tmp) / 'db'); ident = store.create('Video'); info = {'start': 1, 'end': 3, 'offset': 2, 'cues': cue}; store.update(ident, timeline=info)
            duplicate = store.duplicate(store.get(ident)); self.assertEqual(json.loads(store.get(duplicate)['timeline']), info); store.db.close()
