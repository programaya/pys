"""Persistencia de perfiles y exportación real de marca de agua."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import subprocess
import tempfile
import unittest
from pathlib import Path
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from app.ui.profiles_dialog import ProfilesDialog
from app.ui.export_dialog import ExportDialog
from app.store import Store
from app.services.export.render import export


class ProfilesTest(unittest.TestCase):
    def test_assign_rename_delete_without_removing_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); logo = root / 'logo.png'; image = QImage(64, 32, QImage.Format.Format_ARGB32); image.fill(QColor('red')); self.assertTrue(image.save(str(logo)))
            store = Store(root / 'db'); ident = store.create('Tutorial', 'Gessi')
            profile_id = store.save_profile(None, 'Gessi', str(logo), 'bottom_right', 20, 100)
            self.assertEqual(store.profile_for('gessi')['id'], profile_id)
            store.save_profile(profile_id, 'Gessi nuevo', str(logo), 'top_left', 25, 70)
            self.assertEqual(store.get(ident)['application'], 'Gessi nuevo')
            store.delete_profile(profile_id); self.assertTrue(logo.exists()); self.assertEqual(store.get(ident)['application'], 'Gessi nuevo'); store.db.close()
    def test_export_with_visible_watermark(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); logo = root/'logo.png'; video = root/'video.mkv'; voice = root/'voice.wav'; out = root/'out.mp4'
            image = QImage(64,32,QImage.Format.Format_ARGB32); image.fill(QColor('red')); self.assertTrue(image.save(str(logo)))
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=blue:size=160x90:rate=10:duration=2','-c:v','mpeg4',str(video)],check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=duration=0.5',str(voice)],check=True)
            original = logo.read_bytes()
            job = {'source':str(video),'voice':str(voice),'output':str(out),'start':0,'end':2,'offset':0,'resolution':'original','crf':19,'fps':0,'subtitles':False,'watermark':{'logo':str(logo),'position':'bottom_right','size':20,'opacity':100}}
            export(job, lambda _: None, lambda: False)
            result = subprocess.run(['ffmpeg','-v','error','-ss','1','-i',str(out),'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'],capture_output=True,check=True).stdout
            def pixel(x,y): return tuple(result[(y*160+x)*3:(y*160+x)*3+3])
            blue = pixel(20,20); red = pixel(140,70)
            self.assertGreater(blue[2],blue[0]+50); redpoints = [(x,y) for y in range(90) for x in range(160) if pixel(x,y)[0] > pixel(x,y)[2]+50]; self.assertGreater(red[0],red[2]+50, f'red bbox: {min(redpoints) if redpoints else None} {max(redpoints) if redpoints else None}')
            self.assertEqual(logo.read_bytes(), original)
            out2 = root / 'with-subtitles.mp4'; job['output'] = str(out2); job['subtitles'] = True
            job['cues'] = [{'start': '0.1', 'end': '0.8', 'text': 'Hola'}]
            export(job, lambda _: None, lambda: False)
            info = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type', '-of', 'csv=p=0', str(out2)], capture_output=True, text=True, check=True)
            self.assertIn('subtitle', info.stdout)
            job['output'] = str(root / 'complete.mp4'); job['subtitle_mode'] = 'burn'; job['intro'] = {'text':'Inicio', 'duration':1}; job['outro'] = {'text':'Fin', 'duration':1}
            job['subtitle_style'] = {'font':'DejaVu Serif', 'size':20, 'color':'yellow', 'position':'top', 'background':'box'}
            job['cues'] = [{'start':'0.1', 'end':'0.5', 'text':'Hola'}]; job['cuts'] = [{'start':'0.7', 'end':'1.0'}]
            result = export(job, lambda _: None, lambda: False)
            self.assertAlmostEqual(result['duration'], 3.7, delta=.3)

    def test_profile_controls_and_export_selection(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); logo = root / 'logo.png'
            image = QImage(32, 16, QImage.Format.Format_ARGB32); image.fill(QColor('red')); image.save(str(logo))
            store = Store(root / 'db'); project = store.create('Video', 'Gessi'); ident = store.save_profile(None, 'Gessi', str(logo), 'bottom_right', 20, 80)
            dialog = ProfilesDialog(store, project); dialog.refresh(ident)
            self.assertEqual(dialog.logo.text(), str(logo)); self.assertEqual(dialog.position.currentData(), 'bottom_right')
            export_dialog = ExportDialog(store, project)
            self.assertTrue(export_dialog.watermark.isEnabled()); self.assertFalse(export_dialog.watermark.isChecked())
            dialog.close(); export_dialog.close(); store.db.close()
