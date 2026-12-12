"""Exportación real sobre medios sintéticos, sin modificar las fuentes."""
import tempfile
import unittest
from pathlib import Path
import subprocess
from app.services.export.render import ExportCancelled, export, media_info


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name); self.video = self.root / 'video.mkv'; self.voice = self.root / 'voice.wav'; self.output = self.root / 'final.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=blue:size=160x90:rate=10:duration=3', '-f', 'lavfi', '-i', 'sine=frequency=500:duration=3', '-c:v', 'mpeg4', '-c:a', 'pcm_s16le', str(self.video)], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=900:duration=0.8', str(self.voice)], check=True)
        self.job = {'source': str(self.video), 'voice': str(self.voice), 'output': str(self.output), 'start': .2, 'end': 2.5, 'offset': .5, 'resolution': '1080', 'crf': 23, 'fps': 0, 'subtitles': True, 'cues': [{'start': '.5', 'end': '1.2', 'text': 'Hola'}]}
    def tearDown(self): self.tmp.cleanup()
    def test_export_tracks_duration_and_originals(self):
        before_video = self.video.read_bytes(); before_voice = self.voice.read_bytes(); progress = []
        result = export(self.job, progress.append, lambda: False)
        info = media_info(self.output); types = [s['codec_type'] for s in info['streams']]
        self.assertIn('video', types); self.assertIn('audio', types); self.assertIn('subtitle', types)
        codecs = {stream['codec_type']: stream['codec_name'] for stream in info['streams']}
        self.assertEqual(codecs['video'], 'h264'); self.assertEqual(codecs['audio'], 'aac'); self.assertEqual(codecs['subtitle'], 'mov_text')
        self.assertAlmostEqual(result['duration'], 2.3, delta=.25); self.assertEqual((result['width'], result['height']), (160, 90)); self.assertEqual(progress[-1], 100)
        self.assertEqual(before_video, self.video.read_bytes()); self.assertEqual(before_voice, self.voice.read_bytes())
        with self.assertRaises(ValueError): export(self.job, lambda _: None, lambda: False)
    def test_intro_outro_and_subtitle_timing(self):
        """La introducción desplaza voz y subtítulos; el cierre suma duración."""
        self.job['intro'] = {'text': 'Introducción segura: 100%', 'duration': 1}
        self.job['outro'] = {'text': 'Gracias', 'duration': 1}
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 4.3, delta=.3)
        # El cierre debe ser una pantalla oscura, no fotogramas posteriores del video.
        frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '3.7', '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
        self.assertLess(frame[2], 150, 'No se observó la pantalla de cierre en el cuadro final')
        subs = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.output), '-map', '0:s:0', '-f', 'srt', '-'], capture_output=True, text=True, check=True).stdout
        self.assertIn('00:00:01,300 --> 00:00:02,000', subs)
        # Antes del inicio de la locución debe haber silencio, no la voz original.
        import array
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.output), '-map', '0:a:0', '-f', 's16le', '-ac', '1', '-ar', '8000', '-'], capture_output=True, check=True).stdout
        samples = array.array('h'); samples.frombytes(raw)
        self.assertLess(max(abs(x) for x in samples[:4000]), 100)
        self.assertGreater(max(abs(x) for x in samples[12000:16000]), 300)

    def test_card_image_and_video_sequence(self):
        """Imagen y video se muestran en orden y conservan el material original."""
        image = self.root / 'image.bmp'; clip = self.root / 'clip.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:size=160x90', '-frames:v', '1', '-threads', '1', str(image)], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=green:size=160x90:rate=10:duration=1', '-c:v', 'mpeg4', str(clip)], check=True)
        original = image.read_bytes(), clip.read_bytes()
        self.job.update(intro={'text': '', 'duration': 1, 'image': str(image), 'video': str(clip)}, outro={'text': '', 'duration': 1, 'image': str(image)})
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 5.3, delta=.3)
        def pixel(at):
            frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(at), '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
            return frame[:3]
        self.assertGreater(pixel(.5)[0], 180)
        self.assertGreater(pixel(1.5)[1], 80)
        self.assertGreater(pixel(4.7)[0], 180)
        self.assertEqual(original, (image.read_bytes(), clip.read_bytes()))

    def test_outro_image_after_extended_frame(self):
        """El cierre debe aparecer después de extender el último fotograma."""
        image = self.root / 'outro.bmp'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:size=80x160', '-frames:v', '1', '-threads', '1', str(image)], check=True)
        self.job.update(end=.9, offset=.5, extend_last_frame=True, subtitle_mode='none', outro={'text': '', 'duration': 1, 'image': str(image)})
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 2.1, delta=.25)
        frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '1.6', '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
        center = (45 * 160 + 80) * 3
        self.assertGreater(frame[center], 180); self.assertLess(frame[center + 2], 80)

    def test_outro_after_extension_with_cut_and_music(self):
        """El cierre sigue visible con recorte interno y música de fondo."""
        image = self.root / 'outro.bmp'; music = self.root / 'music.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:size=160x90', '-frames:v', '1', '-threads', '1', str(image)], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=duration=0.5', str(music)], check=True)
        self.job.update(end=1.3, offset=.9, cuts=[{'start': .3, 'end': .5}], extend_last_frame=True, subtitle_mode='none', music=str(music), outro={'text': '', 'duration': 1, 'image': str(image)})
        result = export(self.job, lambda _: None, lambda: False)
        frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(result['duration'] - .5), '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
        self.assertGreater(frame[0], 180); self.assertLess(frame[2], 80)

    def test_card_media_with_music_cuts_and_watermark(self):
        image = self.root / 'image.bmp'; music = self.root / 'music.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:size=32x32', '-frames:v', '1', '-threads', '1', str(image)], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=duration=0.5', str(music)], check=True)
        self.job.update(intro={'text': 'Inicio', 'duration': 1, 'image': str(image)}, music=str(music), offset=1.2, cuts=[{'start': .3, 'end': .8}], cues=[{'start': 1.3, 'end': 1.8, 'text': 'Hola'}], watermark={'logo': str(image), 'position': 'top_left', 'size': 20, 'opacity': 100})
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 2.8, delta=.3)
        self.assertIn('subtitle', [stream['codec_type'] for stream in media_info(self.output)['streams']])

    def test_card_colors_render_on_export(self):
        """Los colores elegidos se reflejan en la pantalla y su texto."""
        self.job.update(subtitle_mode='none', intro={'text': 'Inicio', 'duration': 1, 'background': '#ff0000', 'text_background': '#00ff00'})
        export(self.job, lambda _: None, lambda: False)
        frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.4', '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
        pixels = list(zip(frame[0::3], frame[1::3], frame[2::3]))
        self.assertGreater(sum(r > 180 and g < 70 and b < 70 for r, g, b in pixels), 1000)
        self.assertGreater(sum(g > 150 and r < 100 and b < 100 for r, g, b in pixels), 10)

    def test_visual_marks_follow_original_time_through_cut_and_intro(self):
        """Una marca conserva su tiempo cuando se elimina un intervalo anterior."""
        self.job.update(subtitle_mode='none', offset=1.2, cuts=[{'start': .3, 'end': .6}], intro={'text': 'Inicio', 'duration': 1}, annotations=[{'kind': 'rectangle', 'color': 'red', 'start': 1.0, 'end': 1.8, 'x': 20, 'y': 20, 'width': 50, 'height': 50}])
        export(self.job, lambda _: None, lambda: False)
        def red_pixels(at):
            frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(at), '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
            return sum(frame[i] > 130 and frame[i + 1] < 100 and frame[i + 2] < 100 for i in range(0, len(frame), 3))
        self.assertLess(red_pixels(1.2), 10)
        self.assertGreater(red_pixels(1.8), 50)
        self.assertLess(red_pixels(2.5), 10)

    def test_ellipse_mark_and_invalid_coordinates(self):
        """La elipse se dibuja y las marcas fuera del cuadro se rechazan."""
        mark = {'kind': 'ellipse', 'color': 'yellow', 'start': .4, 'end': 1.4, 'x': 10, 'y': 10, 'width': 50, 'height': 60}
        pointer = {'kind': 'pointer', 'color': 'white', 'start': .4, 'end': 1.4, 'x': 70, 'y': 20, 'width': 20, 'height': 40}
        self.job.update(subtitle_mode='none', annotations=[mark, pointer]); export(self.job, lambda _: None, lambda: False)
        frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.5', '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
        self.assertGreater(sum(frame[i] > 130 and frame[i+1] > 130 and frame[i+2] < 100 for i in range(0, len(frame), 3)), 20)
        self.assertGreater(sum(frame[i] > 180 and frame[i+1] > 180 and frame[i+2] > 180 for i in range(0, len(frame), 3)), 20)
        self.job['output'] = str(self.root / 'invalid.mp4'); mark['width'] = 95
        with self.assertRaisesRegex(ValueError, 'Marca 1'): export(self.job, lambda _: None, lambda: False)

    def test_permanent_subtitles_render_into_frames(self):
        """Los subtítulos permanentes alteran la imagen y no agregan pista."""
        self.job['subtitle_mode'] = 'burn'
        export(self.job, lambda _: None, lambda: False)
        info = media_info(self.output)
        self.assertNotIn('subtitle', [stream['codec_type'] for stream in info['streams']])
        frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.6', '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
        self.assertTrue(any(frame[i] > 100 and frame[i+1] > 100 for i in range(0, len(frame), 3)), 'No se observaron píxeles claros del subtítulo')

    def test_background_music_loops_and_preserves_voice_and_subtitles(self):
        """Una pista corta se repite, se mezcla con la voz y conserva subtítulos."""
        import array
        import math
        music = self.root / 'music.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=400:duration=0.35', str(music)], check=True)
        original = music.read_bytes()
        self.job.update(music=str(music), music_volume=20)
        export(self.job, lambda _: None, lambda: False)
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.output), '-map', '0:a:0', '-f', 's16le', '-ac', '1', '-ar', '8000', '-'], capture_output=True, check=True).stdout
        samples = array.array('h'); samples.frombytes(raw)
        def magnitude(start, frequency):
            segment = samples[int(start * 8000):int((start + .2) * 8000)]
            return abs(sum(value * complex(math.cos(2 * math.pi * frequency * i / 8000), -math.sin(2 * math.pi * frequency * i / 8000)) for i, value in enumerate(segment))) / len(segment)
        self.assertGreater(magnitude(.05, 400), 100)
        self.assertGreater(magnitude(.5, 900), 500)
        self.assertGreater(magnitude(1.8, 400), 100)
        self.assertIn('subtitle', [stream['codec_type'] for stream in media_info(self.output)['streams']])
        self.assertEqual(music.read_bytes(), original)

    def test_intro_plays_music_but_delays_voice(self):
        """La locución no se mezcla hasta terminar la introducción."""
        import array
        import math
        music = self.root / 'intro-music.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=400:duration=0.35', str(music)], check=True)
        self.job.update(intro={'text': 'Inicio', 'duration': 1}, offset=.2, music=str(music), music_volume=50, subtitle_mode='none')
        export(self.job, lambda _: None, lambda: False)
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.output), '-map', '0:a:0', '-f', 's16le', '-ac', '1', '-ar', '8000', '-'], capture_output=True, check=True).stdout
        samples = array.array('h'); samples.frombytes(raw)
        def magnitude(start, frequency):
            segment = samples[int(start * 8000):int((start + .2) * 8000)]
            return abs(sum(value * complex(math.cos(2 * math.pi * frequency * i / 8000), -math.sin(2 * math.pi * frequency * i / 8000)) for i, value in enumerate(segment))) / len(segment)
        self.assertGreater(magnitude(.5, 400), 200)
        self.assertLess(magnitude(.5, 900), 30)
        self.assertGreater(magnitude(1.2, 900), 500)

    def test_music_fades_at_start_and_end(self):
        """Comprueba la amplitud de la música en un MP4 generado realmente."""
        import array
        import math
        music = self.root / 'music.wav'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=400:duration=0.35', str(music)], check=True)
        self.job.update(music=str(music), music_volume=100, music_fade=.7)
        export(self.job, lambda _: None, lambda: False)
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.output), '-map', '0:a:0', '-f', 's16le', '-ac', '1', '-ar', '8000', '-'], capture_output=True, check=True).stdout
        samples = array.array('h'); samples.frombytes(raw)
        def magnitude(start):
            segment = samples[int(start * 8000):int((start + .1) * 8000)]
            return abs(sum(value * complex(math.cos(2 * math.pi * 400 * i / 8000), -math.sin(2 * math.pi * 400 * i / 8000)) for i, value in enumerate(segment))) / len(segment)
        middle = magnitude(1.3)
        self.assertGreater(middle, magnitude(.05) * 2)
        self.assertGreater(middle, magnitude(2.15) * 2)

    def test_music_with_cut_and_watermark(self):
        """La mezcla conserva los índices de entradas con cortes y marca de agua."""
        music = self.root / 'music.wav'
        logo = self.root / 'logo.bmp'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=400:duration=0.5', str(music)], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=red:size=32x32', '-frames:v', '1', '-threads', '1', str(logo)], check=True)
        self.job.update(music=str(music), music_volume=20, offset=1.2, cuts=[{'start': .3, 'end': .8}], cues=[{'start': 1.3, 'end': 1.8, 'text': 'Hola'}], watermark={'logo': str(logo), 'position': 'top_left', 'size': 20, 'opacity': 100})
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 1.8, delta=.25)
        self.assertIn('subtitle', [stream['codec_type'] for stream in media_info(self.output)['streams']])

    def test_missing_background_music_is_rejected(self):
        self.job['music'] = str(self.root / 'missing.wav')
        with self.assertRaisesRegex(ValueError, 'música de fondo'): export(self.job, lambda _: None, lambda: False)
        self.assertFalse(self.output.exists())

    def test_cancel_during_ffmpeg_discards_temporary(self):
        cancelled = [False]
        def report(value): cancelled[0] = True
        with self.assertRaises(ExportCancelled): export(self.job, report, lambda: cancelled[0])
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob('.programaya-export-*.mp4')), [])

    def test_remove_wait_and_shift_voice_and_subtitles(self):
        """Elimina espera anterior a la voz y desplaza los tiempos juntos."""
        self.job['offset'] = 1.2; self.job['cuts'] = [{'start': '.3', 'end': '.8'}]
        self.job['cues'] = [{'start': '1.3', 'end': '1.8', 'text': 'Hola'}]
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 1.8, delta=.25)
        subs = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.output), '-map', '0:s:0', '-f', 'srt', '-'], capture_output=True, text=True, check=True).stdout
        self.assertIn('00:00:00,600 --> 00:00:01,100', subs)
        import array
        raw = subprocess.run(['ffmpeg','-v','error','-i',str(self.output),'-map','0:a:0','-f','s16le','-ac','1','-ar','8000','-'], capture_output=True, check=True).stdout
        samples = array.array('h'); samples.frombytes(raw)
        self.assertLess(max(abs(x) for x in samples[:2500]), 100)
        self.assertGreater(max(abs(x) for x in samples[5000:8000]), 300)

    def test_cut_removes_correct_video_interval(self):
        """Los cuadros conservados corresponden al video original tras el corte."""
        changing = self.root / 'changing-cut.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=blue:size=160x90:rate=10:duration=3', '-vf', "drawbox=color=red:t=fill:enable='gte(t,1)'", '-c:v', 'mpeg4', str(changing)], check=True)
        self.job['source'] = str(changing); self.job['offset'] = 1.2; self.job['cuts'] = [{'start': .3, 'end': .8}]; self.job['subtitles'] = False
        export(self.job, lambda _: None, lambda: False)
        def first_pixel(at):
            frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(at), '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
            return frame[0], frame[2]
        red, blue = first_pixel(.2); self.assertGreater(blue, red + 100)
        red, blue = first_pixel(.5); self.assertGreater(red, blue + 100)

    def test_cuts_never_cross_narration_or_caption(self):
        self.job['cuts'] = [{'start': '.6', 'end': '.8'}]
        with self.assertRaisesRegex(ValueError, 'atraviesa la locución'): export(self.job, lambda _: None, lambda: False)
        self.job['cuts'] = [{'start': '1.5', 'end': '1.7'}]
        self.job['cues'] = [{'start': '1.4', 'end': '1.8', 'text': 'texto'}]
        with self.assertRaisesRegex(ValueError, 'atraviesa un subtítulo'): export(self.job, lambda _: None, lambda: False)
        self.assertFalse(self.output.exists())

    def test_cut_start_single_remaining_part(self):
        self.job['offset'] = 1.2; self.job['cuts'] = [{'start': '.2', 'end': '.7'}]; self.job['subtitles'] = False
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 1.8, delta=.25)

    def test_extend_last_frame_to_fit_narration(self):
        """Se extiende la imagen final para conservar la voz completa."""
        changing = self.root / 'changing.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=blue:size=160x90:rate=10:duration=3', '-vf', "drawbox=color=red:t=fill:enable='gte(t,1)'", '-c:v', 'mpeg4', str(changing)], check=True)
        self.job['source'] = str(changing); self.job['start'] = .2; self.job['end'] = .9; self.job['offset'] = .5
        self.job['extend_last_frame'] = True; self.job['subtitles'] = False
        result = export(self.job, lambda _: None, lambda: False)
        self.assertAlmostEqual(result['duration'], 1.1, delta=.2)
        frame = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '0.9', '-i', str(self.output), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
        self.assertGreater(frame[2], frame[0] + 100, 'La imagen extendida no conservó el último fotograma del recorte')

    def test_reject_voice_cut_and_cancel(self):
        self.job['offset'] = 2.2
        with self.assertRaisesRegex(ValueError, 'no entra completa'): export(self.job, lambda _: None, lambda: False)
        self.assertFalse(self.output.exists())
        self.job['offset'] = .5
        with self.assertRaises(ExportCancelled): export(self.job, lambda _: None, lambda: True)
        self.assertFalse(self.output.exists())
