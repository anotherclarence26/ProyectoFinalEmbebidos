"""
Estación de adquisición y control – STM32F411 Black Pill
Trabajo final de Sistemas Embebidos.

Ejecutar:   python estacion_gui.py
"""
import sys

from PySide6.QtWidgets import QApplication

from estacion import tema
from estacion.ventana import VentanaPrincipal


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Estación BP")
    tema.aplicar(app)
    v = VentanaPrincipal()
    v.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
