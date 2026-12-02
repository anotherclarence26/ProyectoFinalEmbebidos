"""
widgets.py – Controles reutilizables de la GUI.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QBrush, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

DIRECCIONES = [f"0x{a:02X}" for a in list(range(0x20, 0x28)) + list(range(0x38, 0x40))]


class Led(QWidget):
    """Indicador circular (encendido / apagado / desconocido)."""

    def __init__(self, color="#2ecc71", diametro=18, parent=None):
        super().__init__(parent)
        self._on = None
        self._color = QColor(color)
        self.setFixedSize(diametro + 2, diametro + 2)

    def set(self, on):
        self._on = on
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width() - 3
        if self._on:
            c = self._color
            borde = c.darker(140)
        elif self._on is None:
            c, borde = QColor("#E6DCCB"), QColor("#C9B9A0")      # sin dato
        else:
            c, borde = QColor("#F1E7D6"), QColor("#B9A584")      # apagado
        p.setBrush(QBrush(c))
        p.setPen(QPen(borde, 1.5))
        p.drawEllipse(1, 1, w, w)
        if self._on:   # brillo
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(255, 255, 255, 150)))
            p.drawEllipse(int(w * 0.25), int(w * 0.2), int(w * 0.35), int(w * 0.3))


# ======================================================================= PCF8574
MODOS = [("4 LEDs (P0–P3) + 4 pulsadores (P4–P7)", 0xF0),
         ("8 salidas (LEDs)", 0x00),
         ("8 entradas (pulsadores)", 0xFF)]


class PanelPcf(QGroupBox):
    """Un PCF8574 con entradas y salidas mezcladas según una máscara.

    Bit de la máscara en 1 -> entrada (pulsador a GND, se lee; siempre se escribe 1).
    Bit en 0 -> salida (LED en modo sink: activo en bajo).
    """
    enviar = Signal(str, object)   # comando, callback

    def __init__(self, titulo: str, direccion: int, mascara: int = 0xF0, parent=None):
        super().__init__(titulo, parent)
        self.mascara = mascara
        lay = QVBoxLayout(self)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Dirección:"))
        self.cb_dir = QComboBox()
        self.cb_dir.addItems(DIRECCIONES)
        self.cb_dir.setCurrentText(f"0x{direccion:02X}")
        fila.addWidget(self.cb_dir)
        fila.addWidget(QLabel("  Uso de los pines:"))
        self.cb_modo = QComboBox()
        for txt, _ in MODOS:
            self.cb_modo.addItem(txt)
        self.cb_modo.setCurrentIndex([m for _, m in MODOS].index(mascara) if mascara in [m for _, m in MODOS] else 0)
        fila.addWidget(self.cb_modo)
        self.ch_inv = QCheckBox("Activo en bajo")
        self.ch_inv.setChecked(True)
        self.ch_inv.setToolTip("LED entre 3V3 y el pin (se enciende con 0) / pulsador a GND (presionado = 0)")
        fila.addWidget(self.ch_inv)
        fila.addStretch()
        lay.addLayout(fila)

        g = QGridLayout()
        self.botones, self.leds, self.etiquetas = [], [], []
        for col, bit in enumerate(range(7, -1, -1)):
            et = QLabel(f"P{bit}")
            g.addWidget(et, 0, col, alignment=Qt.AlignCenter)
            b = QPushButton("●")
            b.setObjectName("pin")
            b.setCheckable(True)
            b.setFixedSize(52, 34)
            b.toggled.connect(self._actualizar_hex)
            b.toggled.connect(lambda on, bit=bit: self._pin_cambiado(bit, on))
            g.addWidget(b, 1, col, alignment=Qt.AlignCenter)
            led = Led("#F5B700", 20)
            g.addWidget(led, 2, col, alignment=Qt.AlignCenter)
            self.botones.insert(0, b)   # botones[bit]
            self.leds.insert(0, led)
            self.etiquetas.insert(0, et)
        g.addWidget(QLabel("Escribir:"), 1, 8)
        g.addWidget(QLabel("Estado:"), 2, 8)
        lay.addLayout(g)

        fila2 = QHBoxLayout()
        self.lb_hex = QLabel("Escribir: 0xFF")
        self.lb_leido = QLabel("Leído: —")
        self.lb_leido.setStyleSheet("font-weight: bold")
        fila2.addWidget(self.lb_hex)
        fila2.addWidget(self.lb_leido)
        fila2.addStretch()
        lay.addLayout(fila2)

        fila3 = QHBoxLayout()
        self.bt_escribir = QPushButton("Escribir 8 bits")
        self.bt_leer = QPushButton("Leer")
        self.bt_todos = QPushButton("Encender LEDs")
        self.bt_ninguno = QPushButton("Apagar LEDs")
        self.bt_prueba = QPushButton("Secuencia de prueba")
        self.ch_auto = QCheckBox("Leer cada")
        self.sp_auto = QSpinBox()
        self.sp_auto.setRange(100, 5000)
        self.sp_auto.setValue(300)
        self.sp_auto.setSuffix(" ms")
        for w in (self.bt_escribir, self.bt_leer, self.bt_todos, self.bt_ninguno, self.bt_prueba,
                  self.ch_auto, self.sp_auto):
            fila3.addWidget(w)
        fila3.addStretch()
        lay.addLayout(fila3)
        self.ch_inmediato = QCheckBox("Escribir al pulsar cada LED")
        self.ch_inmediato.setChecked(True)
        lay.addWidget(self.ch_inmediato)

        self.bt_escribir.clicked.connect(self.escribir)
        self.bt_leer.clicked.connect(self.leer)
        self.bt_todos.clicked.connect(lambda: self._todos(True))
        self.bt_ninguno.clicked.connect(lambda: self._todos(False))
        self.bt_prueba.clicked.connect(lambda: self.enviar.emit(f"PCF TEST {self.direccion_txt()}", None))
        self.cb_modo.currentIndexChanged.connect(self._modo_cambiado)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.leer)
        self.ch_auto.toggled.connect(self._auto)
        self.sp_auto.valueChanged.connect(lambda v: self.timer.setInterval(v))
        self._aplicar_mascara_ui()

    # ---------------------------------------------------------------- utilidades
    def direccion_txt(self) -> str:
        return self.cb_dir.currentText()

    def es_entrada(self, bit: int) -> bool:
        return bool(self.mascara >> bit & 1)

    def _aplicar_mascara_ui(self):
        for bit in range(8):
            b = self.botones[bit]
            entrada = self.es_entrada(bit)
            b.blockSignals(True)
            b.setChecked(False)
            b.setEnabled(not entrada)
            b.setText("IN" if entrada else "●")
            b.setToolTip("Entrada (pulsador)" if entrada else "Salida (LED): pulse para encender/apagar")
            b.blockSignals(False)
            self.leds[bit]._color = QColor("#1F8FFF" if entrada else "#F5B700")
            self.leds[bit].set(None)
            self.etiquetas[bit].setStyleSheet("color:#1F6FD1; font-weight:bold" if entrada else "color:#B07D00; font-weight:bold")
        self._actualizar_hex()

    def configurar_en_placa(self):
        """Envía la máscara al firmware (PCF CFG) para que proteja las entradas."""
        self.enviar.emit(f"PCF CFG {self.direccion_txt()} 0x{self.mascara:02X}", None)

    def _modo_cambiado(self, i):
        self.mascara = MODOS[i][1]
        self._aplicar_mascara_ui()
        self.configurar_en_placa()

    def valor_a_escribir(self) -> int:
        v = 0
        for bit, b in enumerate(self.botones):
            if self.es_entrada(bit):
                v |= 1 << bit             # entradas siempre en 1
                continue
            on = b.isChecked()
            nivel = (not on) if self.ch_inv.isChecked() else on
            if nivel:
                v |= 1 << bit
        return v

    def _actualizar_hex(self, *_):
        self.lb_hex.setText(f"Escribir: 0x{self.valor_a_escribir():02X}")

    def _pin_cambiado(self, bit, on):
        if self.ch_inmediato.isChecked() and not self.es_entrada(bit):
            nivel = (not on) if self.ch_inv.isChecked() else on
            self.enviar.emit(f"PCF PIN {self.direccion_txt()} {bit} {1 if nivel else 0}", None)

    def _todos(self, on):
        inm = self.ch_inmediato.isChecked()
        self.ch_inmediato.setChecked(False)
        for bit, b in enumerate(self.botones):
            if not self.es_entrada(bit):
                b.setChecked(on)
        self.ch_inmediato.setChecked(inm)
        self.escribir()

    def _auto(self, on):
        if on:
            self.timer.start(self.sp_auto.value())
        else:
            self.timer.stop()

    def escribir(self):
        self.enviar.emit(f"PCF WR {self.direccion_txt()} 0x{self.valor_a_escribir():02X}", None)

    def leer(self):
        self.enviar.emit(f"PCF RD {self.direccion_txt()}", self.mostrar_lectura)

    def mostrar_lectura(self, resp: str):
        if not resp.startswith("OK 0x"):
            self.lb_leido.setText("Leído: error")
            for led in self.leds:
                led.set(None)
            return
        v = int(resp.split()[1], 16)
        leds_on, presionados = [], []
        for bit in range(8):
            nivel = bool(v >> bit & 1)
            activo = (not nivel) if self.ch_inv.isChecked() else nivel
            self.leds[bit].set(activo)
            if activo:
                (presionados if self.es_entrada(bit) else leds_on).append(f"P{bit}")
        partes = []
        if self.mascara != 0xFF:
            partes.append(f"LEDs encendidos: {', '.join(leds_on) or 'ninguno'}")
        if self.mascara != 0x00:
            partes.append(f"pulsadores presionados: {', '.join(presionados) or 'ninguno'}")
        self.lb_leido.setText(f"Leído: 0x{v:02X} = {v:08b}b  ({' · '.join(partes)})")


# ======================================================================= Salidas
class PanelSalida(QGroupBox):
    enviar = Signal(str, object)

    def __init__(self, n: int, descripcion: str, parent=None):
        super().__init__(f"Salida {n} – {descripcion}", parent)
        self.n = n
        lay = QHBoxLayout(self)
        self.led = Led("#2ECC71", 26)
        lay.addWidget(self.led)
        self.lb = QLabel("Estado: —")
        self.lb.setMinimumWidth(110)
        lay.addWidget(self.lb)
        for txt in ("ON", "OFF", "TOGGLE"):
            b = QPushButton(txt)
            b.setObjectName(txt.lower())
            b.setMinimumWidth(80)
            b.clicked.connect(lambda _=False, t=txt: self.enviar.emit(f"OUT {self.n} {t}", self.mostrar))
            lay.addWidget(b)
        lay.addStretch()

    def mostrar(self, resp: str):
        p = resp.split()
        if len(p) >= 3 and p[0] == "OK":
            on = p[2] == "ON"
            self.led.set(on)
            self.lb.setText(f"Estado: {'ENCENDIDA' if on else 'apagada'}")


# ======================================================================= PWM
class PanelPwm(QGroupBox):
    enviar = Signal(str, object)

    def __init__(self, n: int, descripcion: str, f_ini: float, d_ini: float, parent=None):
        super().__init__(f"PWM {n} – {descripcion}", parent)
        self.n = n
        lay = QGridLayout(self)
        lay.addWidget(QLabel("Frecuencia:"), 0, 0)
        self.sp_f = QDoubleSpinBox()
        self.sp_f.setRange(1, 100000)
        self.sp_f.setDecimals(1)
        self.sp_f.setSuffix(" Hz")
        self.sp_f.setValue(f_ini)
        self.sp_f.setKeyboardTracking(False)
        self.sp_f.setFixedWidth(150)
        lay.addWidget(self.sp_f, 0, 1)
        lay.setColumnStretch(2, 1)
        fila_pre = QHBoxLayout()
        fila_pre.addStretch()
        for f in (1, 50, 500, 1000, 10000, 20000):
            b = QPushButton(f"{f/1000:g} k" if f >= 1000 else f"{f}")
            b.setFixedWidth(52)
            b.clicked.connect(lambda _=False, f=f: self.sp_f.setValue(f))
            fila_pre.addWidget(b)
        lay.addLayout(fila_pre, 0, 2)

        lay.addWidget(QLabel("Ciclo de trabajo:"), 1, 0)
        self.sp_d = QDoubleSpinBox()
        self.sp_d.setRange(0, 100)
        self.sp_d.setDecimals(1)
        self.sp_d.setSuffix(" %")
        self.sp_d.setValue(d_ini)
        self.sp_d.setKeyboardTracking(False)
        self.sp_d.setFixedWidth(150)
        lay.addWidget(self.sp_d, 1, 1)
        self.sl_d = QSlider(Qt.Horizontal)
        self.sl_d.setRange(0, 1000)
        self.sl_d.setValue(int(d_ini * 10))
        lay.addWidget(self.sl_d, 1, 2)

        self.ch_on = QCheckBox("Salida habilitada")
        self.ch_on.setChecked(True)
        lay.addWidget(self.ch_on, 2, 0)
        self.lb_real = QLabel("Real: —")
        self.lb_real.setStyleSheet("font-weight: bold")
        lay.addWidget(self.lb_real, 2, 1, 1, 2)

        self.sl_d.valueChanged.connect(lambda v: self.sp_d.setValue(v / 10))
        self.sp_d.valueChanged.connect(lambda v: self.sl_d.setValue(int(round(v * 10))))
        # Envío con retardo para no saturar el puerto mientras se arrastra el deslizador
        self._deb = QTimer(self)
        self._deb.setSingleShot(True)
        self._deb.setInterval(120)
        self._deb.timeout.connect(self.aplicar)
        self.sp_f.valueChanged.connect(lambda _: self._deb.start())
        self.sp_d.valueChanged.connect(lambda _: self._deb.start())
        self.ch_on.toggled.connect(lambda _: self._deb.start())

    def aplicar(self):
        en = "ON" if self.ch_on.isChecked() else "OFF"
        self.enviar.emit(f"PWM {self.n} FREQ {self.sp_f.value():g} DUTY {self.sp_d.value():g} {en}", self.mostrar)

    def consultar(self):
        """Lee el estado de la placa y ajusta los controles (sin reenviar nada)."""
        self.enviar.emit(f"PWM {self.n} ?", self._sincronizar)

    def _sincronizar(self, resp: str):
        self.mostrar(resp)
        p = resp.split()
        if len(p) >= 7 and p[0] == "OK":
            for w, v in ((self.sp_f, float(p[3])), (self.sp_d, float(p[5])), (self.sl_d, int(float(p[5]) * 10))):
                w.blockSignals(True)
                w.setValue(v)
                w.blockSignals(False)
            self.ch_on.blockSignals(True)
            self.ch_on.setChecked(p[6] == "ON")
            self.ch_on.blockSignals(False)

    def mostrar(self, resp: str):
        p = resp.split()   # OK n FREQ f DUTY d ON
        if len(p) >= 7 and p[0] == "OK":
            f, d = float(p[3]), float(p[5])
            periodo = 1000.0 / f if f else 0
            self.lb_real.setText(f"Real: {f:.3f} Hz  ·  {d:.2f} %  ·  T = {periodo:.4g} ms  ·  "
                                 f"t_alto = {periodo * d / 100:.4g} ms  ·  {p[6]}")
