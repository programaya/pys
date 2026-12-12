"""Verifica el aislamiento de datos y el instalador de usuario."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.store import Store, data_dir, project_dir


class DeploymentTest(unittest.TestCase):
    def test_update_preserves_previous_application_and_data(self):
        """La actualización conserva los proyectos, datos y aplicación anterior."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); bundle = root / 'paquete'; bundle.mkdir()
            binary = bundle / 'ProgramaYaStudio'; binary.write_text('versión nueva'); binary.chmod(0o755)
            production = root / 'produccion'; application = production / 'aplicacion'; application.mkdir(parents=True)
            old = application / 'ProgramaYaStudio'; old.write_text('versión anterior'); old.chmod(0o755)
            (production / 'iniciar.sh').write_text('lanzador')
            (production / 'datos').mkdir(); (production / 'datos' / 'proyectos.db').write_text('datos')
            subprocess.run(['bash', 'scripts/update-production.sh', str(bundle), str(production)], check=True, capture_output=True, text=True)
            self.assertEqual((application / 'ProgramaYaStudio').read_text(), 'versión nueva')
            backups = list(production.glob('aplicacion-anterior-*/aplicacion/ProgramaYaStudio'))
            self.assertEqual(len(backups), 1); self.assertEqual(backups[0].read_text(), 'versión anterior')
            self.assertEqual((production / 'datos' / 'proyectos.db').read_text(), 'datos')

    def test_project_folders_and_separate_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.dict(os.environ, {'PROGRAMAYA_DATA_DIR': str(root / 'datos'), 'PROGRAMAYA_PROJECTS_DIR': str(root / 'proyectos')}):
                store = Store(); ident = store.create('Un proyecto')
                folder = project_dir(ident)
                self.assertEqual(data_dir(), root / 'datos')
                self.assertEqual(folder, root / 'proyectos' / 'proyecto-000001')
                for name in ('materiales', 'audio', 'subtitulos', 'videos-terminados'):
                    self.assertTrue((folder / name).is_dir())
                store.db.close()

    def test_user_installer_creates_launcher_without_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); bundle = root / 'paquete'; bundle.mkdir()
            binary = bundle / 'ProgramaYaStudio'; binary.write_text('#!/bin/sh\nexit 0\n'); binary.chmod(0o755)
            production = root / 'Programa Ya'; xdg = root / 'menu'
            env = {**os.environ, 'XDG_DATA_HOME': str(xdg)}
            command = ['bash', 'scripts/install-production.sh', str(bundle), str(production)]
            subprocess.run(command, env=env, check=True, capture_output=True, text=True)
            self.assertTrue((production / 'aplicacion' / 'ProgramaYaStudio').exists())
            self.assertTrue((production / 'proyectos').is_dir())
            self.assertTrue((xdg / 'applications' / 'programaya-studio.desktop').exists())
            subprocess.run([str(production / 'iniciar.sh')], env=env, check=True)
            failed = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertTrue(binary.exists())
