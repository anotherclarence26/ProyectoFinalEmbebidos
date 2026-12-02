"""
tema.py – Tema visual claro (crema) de la interfaz.

Se fuerza una paleta clara aunque Windows esté en modo oscuro, y una hoja de estilo (QSS)
con botones de colores: los pines del PCF8574 se ven ámbar al encenderse, ON verde, OFF rojo.
"""
from pathlib import Path

from PySide6.QtGui import QColor, QPalette

_DIR = Path(__file__).resolve().parent.as_posix()

# Paleta base
CREMA = "#FBF5E9"        # fondo de la ventana
PAPEL = "#FFFDF7"        # fondo de paneles y campos
BORDE = "#E4D5BC"        # bordes suaves
TEXTO = "#3B3127"        # texto principal (marrón oscuro)
TEXTO_SUAVE = "#8A7A66"
ACENTO = "#1E8C7E"       # verde azulado (botones principales, pestaña activa)
ACENTO_OSC = "#166B60"
AMBAR = "#F5B700"
AMBAR_OSC = "#C98F00"

# Colores de las curvas (contrastan bien sobre fondo claro)
CURVAS = ["#D35400", "#1F6FD1"]
ESPECTRO = "#8E44AD"


def paleta() -> QPalette:
    p = QPalette()
    c = {
        QPalette.Window: CREMA, QPalette.WindowText: TEXTO, QPalette.Base: PAPEL,
        QPalette.AlternateBase: "#F6EEDD", QPalette.ToolTipBase: "#FFF7DD", QPalette.ToolTipText: TEXTO,
        QPalette.Text: TEXTO, QPalette.Button: "#F3E6CF", QPalette.ButtonText: TEXTO,
        QPalette.BrightText: "#FFFFFF", QPalette.Highlight: ACENTO, QPalette.HighlightedText: "#FFFFFF",
        QPalette.PlaceholderText: TEXTO_SUAVE, QPalette.Link: ACENTO,
    }
    for rol, col in c.items():
        p.setColor(rol, QColor(col))
    for rol in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, rol, QColor("#B5A893"))
    return p


QSS = f"""
QWidget {{ color: {TEXTO}; font-size: 10pt; }}
QMainWindow, QDialog {{ background: {CREMA}; }}
QToolBar {{ background: #F4E8D2; border: none; border-bottom: 1px solid {BORDE}; padding: 4px; spacing: 6px; }}
QStatusBar {{ background: #F4E8D2; color: {TEXTO_SUAVE}; }}

QGroupBox {{
    background: {PAPEL}; border: 1px solid {BORDE}; border-radius: 10px;
    margin-top: 14px; padding: 10px 8px 8px 8px; font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {ACENTO_OSC};
}}
QGroupBox::indicator {{ width: 16px; height: 16px; }}

QTabWidget::pane {{ border: 1px solid {BORDE}; border-radius: 8px; background: {CREMA}; top: -1px; }}
QTabBar::tab {{
    background: #EFE2C9; color: {TEXTO}; padding: 7px 16px; margin-right: 3px;
    border: 1px solid {BORDE}; border-bottom: none; border-top-left-radius: 8px; border-top-right-radius: 8px;
}}
QTabBar::tab:selected {{ background: {ACENTO}; color: white; font-weight: bold; }}
QTabBar::tab:hover:!selected {{ background: #F7EBD3; }}

QPushButton {{
    background: #F3E6CF; border: 1px solid #D9C5A3; border-radius: 7px;
    padding: 5px 12px; color: {TEXTO};
}}
QPushButton:hover {{ background: #F9EED9; border-color: {AMBAR_OSC}; }}
QPushButton:pressed {{ background: #EAD8B8; }}
QPushButton:disabled {{ background: #F1EADC; color: #B5A893; border-color: #E6DCCB; }}
QPushButton:checked {{ background: {ACENTO}; color: white; border-color: {ACENTO_OSC}; }}

QPushButton#primario {{ background: {ACENTO}; color: white; border-color: {ACENTO_OSC}; font-weight: bold; }}
QPushButton#primario:hover {{ background: #24A091; }}
QPushButton#on {{ background: #2ECC71; color: white; border-color: #239B56; font-weight: bold; }}
QPushButton#on:hover {{ background: #45D785; }}
QPushButton#off {{ background: #E74C3C; color: white; border-color: #B03A2E; font-weight: bold; }}
QPushButton#off:hover {{ background: #EC6658; }}
QPushButton#toggle {{ background: {AMBAR}; color: #4A3500; border-color: {AMBAR_OSC}; font-weight: bold; }}
QPushButton#toggle:hover {{ background: #FFC933; }}

/* Botones de cada pin del PCF8574 */
QPushButton#pin {{
    background: #FFF6DC; border: 2px solid #E8C25A; border-radius: 10px;
    color: #D9A520; font-size: 15pt; font-weight: bold; min-height: 30px; padding: 0;
}}
QPushButton#pin:hover {{ background: #FFEDB8; border-color: {AMBAR_OSC}; }}
QPushButton#pin:checked {{ background: {AMBAR}; border-color: #B07D00; color: #FFFFFF; }}
QPushButton#pin:disabled {{
    background: #E7F1FB; border: 2px solid #9EC5EA; color: #2F6FA8; font-size: 9pt;
}}

QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{
    background: {PAPEL}; border: 1px solid #D9C5A3; border-radius: 6px; padding: 3px 6px;
    selection-background-color: {ACENTO};
}}
QAbstractSpinBox {{ padding-right: 22px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border; width: 20px; background: #F3E6CF; border-left: 1px solid #D9C5A3;
}}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: 6px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: 6px; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: #FFE7A8; }}
QAbstractSpinBox::up-arrow {{ image: url({_DIR}/flecha_arriba.png); width: 10px; height: 8px; }}
QAbstractSpinBox::down-arrow {{ image: url({_DIR}/flecha_abajo.png); width: 10px; height: 8px; }}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {{ border: 1px solid {ACENTO}; }}
QComboBox QAbstractItemView {{ background: {PAPEL}; selection-background-color: {ACENTO}; selection-color: white; }}

QCheckBox {{ spacing: 6px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #C9B28A; border-radius: 4px; background: {PAPEL}; }}
QCheckBox::indicator:checked {{ background: {ACENTO}; border-color: {ACENTO_OSC}; image: url({_DIR}/check.png); }}
QGroupBox::indicator {{ border: 1px solid #C9B28A; border-radius: 4px; background: {PAPEL}; }}
QGroupBox::indicator:checked {{ background: {ACENTO}; border-color: {ACENTO_OSC}; image: url({_DIR}/check.png); }}

QSlider::groove:horizontal {{ height: 6px; background: #EADBC0; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACENTO}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: white; border: 2px solid {ACENTO}; width: 16px; margin: -6px 0; border-radius: 9px; }}

QPlainTextEdit, QTextEdit {{ background: {PAPEL}; border: 1px solid {BORDE}; border-radius: 6px;
    font-family: Consolas, "Courier New", monospace; font-size: 9pt; }}
QDockWidget::title {{ background: #F4E8D2; padding: 4px 8px; }}
QSplitter::handle {{ background: {BORDE}; }}
QToolTip {{ background: #FFF7DD; color: {TEXTO}; border: 1px solid {BORDE}; }}
"""


def aplicar(app):
    app.setStyle("Fusion")
    app.setPalette(paleta())
    app.setStyleSheet(QSS)
