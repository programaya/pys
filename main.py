"""Punto de entrada de ProgramaYa Studio y sus procesos auxiliares."""
import importlib
import logging
import sys
from app.utils.workers import WORKERS


def main() -> int:
    """Despacha trabajadores empaquetados o inicia la interfaz de escritorio."""
    if len(sys.argv) > 1 and sys.argv[1].startswith('--worker='):
        name = sys.argv[1].partition('=')[2]
        if name not in WORKERS:
            print('Proceso auxiliar desconocido.', file=sys.stderr)
            return 2
        sys.argv = [sys.argv[0], *sys.argv[2:]]
        return importlib.import_module(WORKERS[name]).main()
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    from app.store import data_dir
    from app.ui.window import Window
    logging.basicConfig(filename=data_dir() / 'studio.log', level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    app = QApplication(sys.argv)
    app.setApplicationName('ProgramaYa Studio')
    window = Window()
    window.show()
    QTimer.singleShot(0, window.daily_backup)
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
