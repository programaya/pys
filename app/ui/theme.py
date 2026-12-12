"""Paleta y estilos compartidos para la interfaz de escritorio."""
from pathlib import Path

COLORS: dict[str, str] = {
    'primary': '#2563EB', 'primary_hover': '#1D4ED8', 'navigation': '#172B4D',
    'background': '#F1F5F9', 'surface': '#FFFFFF', 'border': '#CBD5E1',
    'text': '#1E293B', 'muted': '#64748B', 'success': '#16A34A',
    'warning': '#D97706', 'error': '#DC2626', 'video': '#0F172A',
}


def stylesheet() -> str:
    """Devuelve estilos Qt reutilizables sin depender de fuentes externas."""
    c = COLORS
    check_icon = (Path(__file__).resolve().parent / 'assets' / 'check.svg').as_posix()
    return f"""
        QWidget {{ color: {c['text']}; font-family: 'Inter', 'Segoe UI', sans-serif; font-size: 14px; }}
        QMainWindow, QDialog, QWidget#workspace {{ background: {c['background']}; }}
        QGroupBox {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: 6px; margin-top: 10px; padding: 10px; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
        QWidget#exportSection {{ background: {c['surface']}; color: {c['text']}; }}
        QWidget#editorPanel {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px; }}
        QWidget#editorPanel QLabel {{ color: {c['text']}; border: none; }}
        QLabel#editorTitle {{ color: {c['navigation']}; font-size: 18px; font-weight: bold; }}
        QWidget#exportSection QLabel, QWidget#exportSection QCheckBox {{ color: {c['text']}; }}
        QLabel#brand {{ color: {c['navigation']}; font-size: 23px; font-weight: bold; }}
        QLabel#sectionTitle {{ color: {c['navigation']}; font-size: 18px; font-weight: bold; }}
        QLabel#notice {{ color: {c['muted']}; }}
        QLabel#emptyVideo {{ background: {c['video']}; color: white; border-radius: 6px; padding: 24px; font-size: 18px; }}
        QPushButton, QToolButton {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 7px 10px; min-height: 22px; }}
        QPushButton:hover, QToolButton:hover {{ border-color: {c['primary']}; background: #EFF6FF; }}
        QPushButton:pressed, QToolButton:pressed {{ background: #DBEAFE; }}
        QPushButton:focus, QToolButton:focus, QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 2px solid {c['primary']}; }}
        QPushButton:disabled, QToolButton:disabled {{ color: #52647B; background: #E2E8F0; border-color: #CBD5E1; }}
        QPushButton[role="primary"] {{ color: white; background: {c['primary']}; border-color: {c['primary']}; font-weight: bold; }}
        QPushButton[role="primary"]:hover {{ background: {c['primary_hover']}; }}
        QPushButton[role="primary"]:disabled {{ color: #52647B; background: #E2E8F0; border-color: #CBD5E1; }}
        QListWidget, QTextEdit, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTableWidget {{ background: white; border: 1px solid {c['border']}; border-radius: 6px; padding: 4px; selection-background-color: {c['primary']}; selection-color: white; }}
        QHeaderView::section {{ background: #E2E8F0; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px; font-weight: bold; }}
        QTableCornerButton::section {{ background: #E2E8F0; border: 1px solid {c['border']}; }}
        QCheckBox {{ spacing: 7px; }}
        QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid #475569; border-radius: 3px; background: white; }}
        QCheckBox::indicator:checked {{ background: {c['primary']}; border-color: {c['primary']}; image: url("{check_icon}"); }}
        QCheckBox::indicator:disabled {{ background: #E2E8F0; border-color: #94A3B8; }}
        QCheckBox::indicator:checked:disabled {{ background: #64748B; border-color: #64748B; }}
        QScrollBar:vertical {{ background: #E2E8F0; width: 16px; margin: 0; }}
        QScrollBar:horizontal {{ background: #E2E8F0; height: 16px; margin: 0; }}
        QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{ background: #64748B; border: 2px solid #E2E8F0; border-radius: 7px; min-height: 30px; min-width: 30px; }}
        QScrollBar::handle:hover {{ background: #334155; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: #E2E8F0; }}
        QSlider::groove:horizontal {{ height: 6px; background: #CBD5E1; border-radius: 3px; }}
        QSlider::sub-page:horizontal {{ background: {c['primary']}; border-radius: 3px; }}
        QSlider::handle:horizontal {{ background: {c['primary']}; border: 2px solid white; width: 16px; margin: -7px 0; border-radius: 10px; }}
        QSlider::handle:horizontal:hover {{ background: #1E40AF; }}
        QListWidget::item {{ padding: 8px; border-radius: 6px; }}
        QListWidget::item:selected {{ background: #DBEAFE; color: {c['navigation']}; }}
        QTabWidget::pane {{ border: 1px solid {c['border']}; border-radius: 6px; background: white; }}
        QTabBar::tab {{ background: #E2E8F0; padding: 8px 10px; margin-right: 3px; border-top-left-radius: 6px; border-top-right-radius: 6px; }}
        QTabBar::tab:selected {{ background: {c['primary']}; color: white; font-weight: bold; }}
        QTabBar::tab:hover:!selected {{ background: #DBEAFE; }}
        QProgressBar {{ border: 1px solid {c['border']}; border-radius: 6px; text-align: center; background: white; }}
        QProgressBar::chunk {{ background: {c['primary']}; border-radius: 5px; }}
        QToolTip {{ color: {c['text']}; background: {c['surface']}; border: 1px solid {c['border']}; padding: 5px; }}
        QVideoWidget {{ background: {c['video']}; }}
    """
