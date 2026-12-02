"""
ventana.py – Ventana principal de la Estación de adquisición y control.
"""
from __future__ import annotations

import csv
import json
import time
from collections import deque
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QFont, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDockWidget, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
    QPushButton, QSpinBox, QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from . import dsp
from .enlace import Enlace, listar_puertos
from .widgets import Led, PanelPcf, PanelPwm, PanelSalida

COLORES = ["#D35400", "#1F6FD1"]
CONFIG_DEFECTO = Path.home() / ".estacion_bp.json"


class VentanaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Estación de adquisición y control – STM32F411 Black Pill")
        self.resize(1280, 860)
        pg.setConfigOptions(antialias=True, background="#FFFDF7", foreground="#3B3127")

        self.enlace = Enlace(self)
        self.enlace.estado.connect(self._on_estado)
        self.enlace.linea_rx.connect(lambda l: self._log("←", l))
        self.enlace.linea_tx.connect(lambda l: self._log("→", l))
        self.enlace.error.connect(self._on_error)
        self.enlace.muestra_adc.connect(self._on_muestra)
        self.enlace.bloque.connect(self._on_bloque)
        self.enlace.fft_mcu.connect(self._on_fft_mcu)

        self._crear_barra_conexion()
        tabs = QTabWidget()
        tabs.addTab(self._tab_digital(), "E/S digital y PCF8574")
        tabs.addTab(self._tab_pwm(), "PWM")
        tabs.addTab(self._tab_adc(), "ADC en tiempo real")
        tabs.addTab(self._tab_fft(), "FFT")
        self.setCentralWidget(tabs)
        self._crear_log()
        self._crear_menu()
        self._habilitar(False)
        self.statusBar().showMessage("Seleccione el puerto de la Black Pill y pulse Conectar")
        self._refrescar_puertos()
        self.cargar_config(CONFIG_DEFECTO, silencioso=True)

    # ================================================================ conexión
    def _crear_barra_conexion(self):
        tb = self.addToolBar("Conexión")
        tb.setMovable(False)
        tb.addWidget(QLabel(" Puerto: "))
        self.cb_puerto = QComboBox()
        self.cb_puerto.setMinimumWidth(330)
        tb.addWidget(self.cb_puerto)
        bt_ref = QPushButton("↻")
        bt_ref.setToolTip("Actualizar lista de puertos")
        bt_ref.clicked.connect(self._refrescar_puertos)
        tb.addWidget(bt_ref)
        tb.addWidget(QLabel("  Baudios: "))
        self.cb_baud = QComboBox()
        self.cb_baud.addItems(["115200", "9600", "57600", "230400", "460800", "921600"])
        self.cb_baud.setToolTip("En USB CDC no importa; en modo UART debe ser 115200")
        tb.addWidget(self.cb_baud)
        self.bt_conectar = QPushButton("Conectar")
        self.bt_conectar.setObjectName("primario")
        self.bt_conectar.setMinimumWidth(110)
        self.bt_conectar.clicked.connect(self._conectar_desconectar)
        tb.addWidget(self.bt_conectar)
        tb.addSeparator()
        self.led_con = Led("#2ECC71", 20)
        self.led_con.set(False)
        tb.addWidget(self.led_con)
        self.lb_con = QLabel(" Desconectado ")
        self.lb_con.setMinimumWidth(260)
        tb.addWidget(self.lb_con)
        self.bt_ping = QPushButton("PING")
        self.bt_ping.clicked.connect(self._ping)
        tb.addWidget(self.bt_ping)
        self._t_ping = 0.0

    def _refrescar_puertos(self):
        actual = self.cb_puerto.currentData()
        self.cb_puerto.clear()
        for dev, desc in listar_puertos():
            self.cb_puerto.addItem(f"{dev}  –  {desc}", dev)
        for extra in ("/tmp/ttyESTACION",):
            if Path(extra).exists():
                self.cb_puerto.addItem(f"{extra}  –  firmware simulado en PC", extra)
        self.cb_puerto.addItem("DEMO  –  dispositivo simulado (sin placa)", "DEMO")
        i = self.cb_puerto.findData(actual)
        if i >= 0:
            self.cb_puerto.setCurrentIndex(i)
        else:   # preferir la Black Pill si aparece
            for i in range(self.cb_puerto.count()):
                if "★" in self.cb_puerto.itemText(i):
                    self.cb_puerto.setCurrentIndex(i)
                    break

    def _conectar_desconectar(self):
        if self.enlace.conectado:
            self._detener_stream_local()
            self.enlace.cerrar()
            return
        puerto = self.cb_puerto.currentData()
        if not puerto:
            QMessageBox.warning(self, "Puerto", "No hay puertos disponibles.")
            return
        if self.enlace.abrir(puerto, int(self.cb_baud.currentText())):
            self.enlace.enviar("ID", self._on_id)

    def _on_id(self, resp):
        if resp.startswith("OK"):
            self.lb_con.setText(" " + resp[3:] + " ")
            # sincronizar la GUI con el estado actual de la placa
            self.enlace.enviar("OUT 1 ?", self.sal1.mostrar)
            self.enlace.enviar("OUT 2 ?", self.sal2.mostrar)
            self.pwm1.consultar()
            self.pwm2.consultar()
            self.enlace.enviar("I2C SCAN", self._on_scan, timeout=5.0)
            self.pcf_leds.configurar_en_placa()
            if self.pcf_in.isChecked():
                self.pcf_in.configurar_en_placa()

    def _on_estado(self, ok, texto):
        self.led_con.set(ok)
        self.lb_con.setText(f" {texto} ")
        self.bt_conectar.setText("Desconectar" if ok else "Conectar")
        self.cb_puerto.setEnabled(not ok)
        self._habilitar(ok)
        self.statusBar().showMessage(texto, 5000)
        if not ok:
            self._detener_stream_local()
            self.pcf_leds.ch_auto.setChecked(False)
            self.pcf_in.ch_auto.setChecked(False)

    def _habilitar(self, ok):
        for w in self.findChildren(QGroupBox):
            w.setEnabled(ok)
        self.bt_ping.setEnabled(ok)
        self.le_cmd.setEnabled(ok)

    def _ping(self):
        self._t_ping = time.perf_counter()
        self.enlace.enviar("PING", lambda r: self.statusBar().showMessage(
            f"{r}  (ida y vuelta {1000 * (time.perf_counter() - self._t_ping):.1f} ms)", 5000))

    def _on_error(self, msg):
        self.statusBar().showMessage("⚠ " + msg, 8000)
        self._log("!", msg)

    def _env(self, comando, callback=None):
        self.enlace.enviar(comando, callback)

    # ================================================================ pestaña digital
    def _tab_digital(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        g_scan = QGroupBox("Bus I2C")
        h = QHBoxLayout(g_scan)
        bt = QPushButton("Escanear I2C")
        bt.clicked.connect(lambda: self.enlace.enviar("I2C SCAN", self._on_scan, timeout=5.0))
        h.addWidget(bt)
        self.lb_scan = QLabel("Dispositivos: —")
        self.lb_scan.setStyleSheet("font-weight: bold")
        h.addWidget(self.lb_scan)
        h.addStretch()
        lay.addWidget(g_scan)

        self.pcf_leds = PanelPcf("PCF8574 #1 – salidas (LEDs)", 0x20, 0x00)
        self.pcf_leds.enviar.connect(self._env)
        lay.addWidget(self.pcf_leds)
        # Segundo expansor: se activa solo si el escaneo I2C lo encuentra
        self.pcf_in = PanelPcf("PCF8574 #2 – entradas (pulsadores o cables a GND)", 0x21, 0xFF)
        self.pcf_in.enviar.connect(self._env)
        self.pcf_in.setCheckable(True)
        self.pcf_in.setChecked(False)
        self.pcf_in.toggled.connect(self._segundo_pcf)
        lay.addWidget(self.pcf_in)

        h2 = QHBoxLayout()
        self.sal1 = PanelSalida(1, "LED de la placa (PC13)")
        self.sal2 = PanelSalida(2, "LED externo (PB12)")
        for s in (self.sal1, self.sal2):
            s.enviar.connect(self._env)
            h2.addWidget(s)
        lay.addLayout(h2)
        lay.addStretch()
        return w

    def _segundo_pcf(self, on):
        if not on:
            self.pcf_in.ch_auto.setChecked(False)
        elif self.enlace.conectado:
            self.pcf_in.configurar_en_placa()

    def _on_scan(self, resp):
        if resp.startswith("ERR I2C_BUS"):
            self.lb_scan.setText("Bus I2C bloqueado: falta el PCF8574 o las pull-ups de SDA/SCL (PB7/PB6)")
            return
        if not resp.startswith("OK"):
            self.lb_scan.setText("Dispositivos: error en el escaneo")
            return
        p = resp.split()[1:]
        self.lb_scan.setText("Dispositivos: " + (" ".join(p) if p else "ninguno"))
        # activar automáticamente el panel del segundo expansor si responde
        if self.pcf_in.direccion_txt() in p and not self.pcf_in.isChecked():
            self.pcf_in.setChecked(True)
        if "NONE" in p:
            self.lb_scan.setText("Dispositivos: ninguno (revise SDA/SCL, pull-ups y alimentación)")

    # ================================================================ pestaña PWM
    def _tab_pwm(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.pwm1 = PanelPwm(1, "TIM2_CH1 en PA5 (LED / osciloscopio)", 1000, 50)
        self.pwm2 = PanelPwm(2, "TIM1_CH1 en PA8 (segundo canal, osciloscopio)", 2000, 25)
        for p in (self.pwm1, self.pwm2):
            p.enviar.connect(self._env)
            lay.addWidget(p)
        nota = QLabel("f = f_TIM / ((PSC+1)(ARR+1)),  D = CCR / (ARR+1).  f_TIM = 96 MHz para TIM1 y TIM2. "
                      "El firmware elige el PSC mínimo para maximizar la resolución y devuelve la frecuencia real.")
        nota.setWordWrap(True)
        lay.addWidget(nota)
        lay.addStretch()
        return w

    # ================================================================ pestaña ADC
    def _tab_adc(self):
        w = QWidget()
        lay = QHBoxLayout(w)
        g = QGroupBox("Adquisición")
        f = QFormLayout(g)
        self.cb_adc_ch = QComboBox()
        self.cb_adc_ch.addItems(["Ambos canales", "Canal 0 – PA1 (potenciómetro 1)", "Canal 1 – PA4 (potenciómetro 2)"])
        f.addRow("Canal:", self.cb_adc_ch)
        self.sp_adc_ms = QSpinBox()
        self.sp_adc_ms.setRange(1, 60000)
        self.sp_adc_ms.setValue(20)
        self.sp_adc_ms.setSuffix(" ms")
        self.lb_adc_hz = QLabel()
        self.sp_adc_ms.valueChanged.connect(lambda v: self.lb_adc_hz.setText(f"= {1000 / v:.1f} muestras/s por canal"))
        self.sp_adc_ms.valueChanged.emit(20)
        f.addRow("Periodo de envío:", self.sp_adc_ms)
        f.addRow("", self.lb_adc_hz)
        self.sp_adc_fs = QDoubleSpinBox()
        self.sp_adc_fs.setRange(1, 50000)
        self.sp_adc_fs.setValue(1000)
        self.sp_adc_fs.setSuffix(" Hz")
        bt_fs = QPushButton("Aplicar fs del ADC")
        bt_fs.clicked.connect(lambda: self._env(f"ADC FS {self.sp_adc_fs.value():g}",
                                                lambda r: self.statusBar().showMessage(f"fs ADC = {r[3:]} Hz", 4000)))
        f.addRow("fs interna (TIM3):", self.sp_adc_fs)
        f.addRow("", bt_fs)
        self.bt_stream = QPushButton("▶ Iniciar envío continuo")
        self.bt_stream.setObjectName("primario")
        self.bt_stream.setCheckable(True)
        self.bt_stream.toggled.connect(self._stream)
        f.addRow(self.bt_stream)
        bt_rd = QPushButton("Leer una vez")
        bt_rd.clicked.connect(lambda: self._env("ADC RD ALL", self._on_rd))
        f.addRow(bt_rd)
        self.sp_ventana = QSpinBox()
        self.sp_ventana.setRange(2, 600)
        self.sp_ventana.setValue(10)
        self.sp_ventana.setSuffix(" s")
        f.addRow("Ventana de la gráfica:", self.sp_ventana)
        bt_limp = QPushButton("Limpiar gráfica")
        bt_limp.clicked.connect(self._limpiar_adc)
        f.addRow(bt_limp)
        bt_csv = QPushButton("Exportar CSV…")
        bt_csv.clicked.connect(self._csv_adc)
        f.addRow(bt_csv)

        self.lb_adc = []
        for ch in range(2):
            lb = QLabel(f"Canal {ch}: —")
            lb.setStyleSheet(f"color:{COLORES[ch]}; font-weight:bold")
            lb.setWordWrap(True)
            f.addRow(lb)
            self.lb_adc.append(lb)
        g.setMaximumWidth(360)
        lay.addWidget(g)

        self.plot_adc = pg.PlotWidget(title="Voltaje vs tiempo")
        self.plot_adc.setLabel("left", "Voltaje", units="V")
        self.plot_adc.setLabel("bottom", "Tiempo", units="s")
        self.plot_adc.setYRange(0, 3.3)
        self.plot_adc.showGrid(x=True, y=True, alpha=0.3)
        self.plot_adc.addLegend()
        self.curvas = [self.plot_adc.plot(pen=pg.mkPen(COLORES[c], width=2), name=f"Canal {c}") for c in range(2)]
        lay.addWidget(self.plot_adc, 1)

        self.datos = [deque(maxlen=200000), deque(maxlen=200000)]  # (t, raw, v)
        self._t_ini = None
        self.timer_plot = QTimer(self)
        self.timer_plot.timeout.connect(self._refrescar_plot)
        self.timer_plot.start(40)
        return w

    def _stream(self, on):
        if on:
            ch = ["ALL", "0", "1"][self.cb_adc_ch.currentIndex()]
            self._env(f"ADC STREAM {ch} {self.sp_adc_ms.value()}")
            self.bt_stream.setText("■ Detener envío continuo")
        else:
            if self.enlace.conectado:
                self._env("ADC STOP")
            self.bt_stream.setText("▶ Iniciar envío continuo")

    def _detener_stream_local(self):
        self.bt_stream.blockSignals(True)
        self.bt_stream.setChecked(False)
        self.bt_stream.setText("▶ Iniciar envío continuo")
        self.bt_stream.blockSignals(False)

    def _on_rd(self, resp):
        p = resp.split()
        if len(p) == 5:
            for ch in range(2):
                self.lb_adc[ch].setText(f"Canal {ch}: {p[1 + 2 * ch]} cuentas = {p[2 + 2 * ch]} V")

    def _on_muestra(self, ch, raw, v, t):
        if ch > 1:
            return
        if self._t_ini is None:
            self._t_ini = t
        self.datos[ch].append((t - self._t_ini, raw, v))

    def _refrescar_plot(self):
        for ch in range(2):
            d = self.datos[ch]
            if not d:
                self.curvas[ch].setData([], [])
                continue
            tmax = d[-1][0]
            ventana = [x for x in d if x[0] >= tmax - self.sp_ventana.value()] if len(d) < 20000 else \
                list(d)[-20000:]
            arr = np.array(ventana)
            self.curvas[ch].setData(arr[:, 0], arr[:, 2])
            vv = arr[:, 2]
            self.lb_adc[ch].setText(
                f"Canal {ch}: {int(arr[-1, 1])} cuentas = {vv[-1]:.3f} V\n"
                f"   mín {vv.min():.3f} V · máx {vv.max():.3f} V · prom {vv.mean():.3f} V  ({len(vv)} muestras)")

    def _limpiar_adc(self):
        for d in self.datos:
            d.clear()
        self._t_ini = None

    def _csv_adc(self):
        if not any(self.datos):
            QMessageBox.information(self, "CSV", "No hay datos adquiridos.")
            return
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar datos del ADC", "adc_datos.csv", "CSV (*.csv)")
        if not ruta:
            return
        with open(ruta, "w", newline="") as fh:
            wr = csv.writer(fh)
            wr.writerow(["canal", "t_s", "raw", "voltios"])
            for ch in range(2):
                for t, raw, v in self.datos[ch]:
                    wr.writerow([ch, f"{t:.3f}", raw, f"{v:.4f}"])
            for ch in range(2):
                if self.datos[ch]:
                    vv = np.array([x[2] for x in self.datos[ch]])
                    wr.writerow([f"# canal {ch}: min={vv.min():.4f} max={vv.max():.4f} prom={vv.mean():.4f}"])
        self.statusBar().showMessage(f"Datos guardados en {ruta}", 5000)

    # ================================================================ pestaña FFT
    def _tab_fft(self):
        w = QWidget()
        lay = QHBoxLayout(w)
        g = QGroupBox("Captura de bloque y FFT")
        f = QFormLayout(g)
        self.cb_fft_ch = QComboBox()
        self.cb_fft_ch.addItems(["Canal 0 – PA1", "Canal 1 – PA4"])
        f.addRow("Canal:", self.cb_fft_ch)
        self.cb_n = QComboBox()
        self.cb_n.addItems(["256", "512", "1024", "2048"])
        self.cb_n.setCurrentText("1024")
        f.addRow("N (muestras):", self.cb_n)
        self.sp_fs = QDoubleSpinBox()
        self.sp_fs.setRange(10, 50000)
        self.sp_fs.setDecimals(0)
        self.sp_fs.setValue(10000)
        self.sp_fs.setSuffix(" Hz")
        f.addRow("fs:", self.sp_fs)
        self.cb_ventana = QComboBox()
        self.cb_ventana.addItems(["Hann", "Hamming"])
        f.addRow("Ventana:", self.cb_ventana)
        self.cb_escala = QComboBox()
        self.cb_escala.addItems(["dBV", "Lineal (V)"])
        self.cb_escala.currentIndexChanged.connect(lambda _: self._dibujar_fft())
        f.addRow("Escala:", self.cb_escala)
        self.sp_fesp = QDoubleSpinBox()
        self.sp_fesp.setRange(0, 1e6)
        self.sp_fesp.setDecimals(1)
        self.sp_fesp.setSuffix(" Hz")
        self.sp_fesp.setSpecialValueText("(sin referencia)")
        self.sp_fesp.setToolTip("Frecuencia del generador de funciones, para calcular el error")
        f.addRow("f esperada:", self.sp_fesp)
        self.lb_res = QLabel()
        self.lb_res.setWordWrap(True)
        f.addRow(self.lb_res)
        for wdg in (self.cb_n, self.sp_fs):
            (wdg.currentIndexChanged if isinstance(wdg, QComboBox) else wdg.valueChanged).connect(self._info_res)
        self._info_res()

        bt_cap = QPushButton("Capturar y calcular FFT (PC)")
        bt_cap.setObjectName("primario")
        bt_cap.clicked.connect(self._capturar)
        f.addRow(bt_cap)
        self.ch_cont = QCheckBox("Captura continua")
        self.ch_cont.toggled.connect(lambda on: on and self._capturar())
        f.addRow(self.ch_cont)
        bt_mcu = QPushButton("FFT en el STM32 (CMSIS-DSP)")
        bt_mcu.clicked.connect(lambda: self._env(
            f"FFT {self.cb_fft_ch.currentIndex()} {self.cb_n.currentText()} {self.sp_fs.value():g}"))
        f.addRow(bt_mcu)
        bt_csv = QPushButton("Exportar bloque y espectro (CSV)…")
        bt_csv.clicked.connect(self._csv_fft)
        f.addRow(bt_csv)

        self.lb_fft = QLabel("—")
        self.lb_fft.setWordWrap(True)
        self.lb_fft.setTextFormat(Qt.RichText)
        f.addRow(self.lb_fft)
        self.lb_mcu = QLabel("")
        self.lb_mcu.setWordWrap(True)
        self.lb_mcu.setTextFormat(Qt.RichText)
        f.addRow(self.lb_mcu)
        g.setMaximumWidth(380)
        lay.addWidget(g)

        sp = QSplitter(Qt.Vertical)
        self.plot_t = pg.PlotWidget(title="Señal en el tiempo (bloque capturado)")
        self.plot_t.setLabel("left", "Voltaje", units="V")
        self.plot_t.setLabel("bottom", "Tiempo", units="s")
        self.plot_t.showGrid(x=True, y=True, alpha=0.3)
        self.curva_t = self.plot_t.plot(pen=pg.mkPen(COLORES[0], width=1.5), symbol="o", symbolSize=3,
                                        symbolBrush=COLORES[0])
        self.plot_f = pg.PlotWidget(title="Espectro de amplitud")
        self.plot_f.setLabel("bottom", "Frecuencia", units="Hz")
        self.plot_f.showGrid(x=True, y=True, alpha=0.3)
        self.curva_f = self.plot_f.plot(pen=pg.mkPen("#9b59b6", width=1.5))
        self.marca = pg.ScatterPlotItem(size=12, brush=pg.mkBrush("#e74c3c"))
        self.plot_f.addItem(self.marca)
        self.texto_pico = pg.TextItem(color="#e74c3c", anchor=(0, 1))
        self.plot_f.addItem(self.texto_pico)
        sp.addWidget(self.plot_t)
        sp.addWidget(self.plot_f)
        lay.addWidget(sp, 1)
        self.res_fft = None
        self.raw_fft = None
        return w

    def _info_res(self, *_):
        n, fs = int(self.cb_n.currentText()), self.sp_fs.value()
        self.lb_res.setText(f"Δf = fs/N = {fs / n:.3f} Hz   ·   f máx visible = fs/2 = {fs / 2:g} Hz\n"
                            f"Duración del bloque = N/fs = {1000 * n / fs:.1f} ms")

    def _capturar(self):
        ch, n, fs = self.cb_fft_ch.currentIndex(), self.cb_n.currentText(), self.sp_fs.value()
        timeout = 2.0 + int(n) / fs
        self.enlace.enviar(f"ADC BLOCK {ch} {n} {fs:g}", None, timeout=timeout)

    def _on_bloque(self, n, fs, ch, raw):
        self.raw_fft = raw
        try:
            self.res_fft = dsp.analizar(raw, fs, self.cb_ventana.currentText())
        except ValueError as e:
            self._on_error(str(e))
            return
        self._dibujar_fft()
        if self.ch_cont.isChecked():
            QTimer.singleShot(150, self._capturar)

    def _dibujar_fft(self):
        r = self.res_fft
        if r is None:
            return
        self.curva_t.setData(r["t"], r["v"])
        db = self.cb_escala.currentIndex() == 0
        y = r["amp_db"] if db else r["amp"]
        self.plot_f.setLabel("left", "Amplitud", units="dBV" if db else "V")
        self.curva_f.setData(r["f"], y)
        self.marca.setData([r["fpico"]], [y[r["k"]]])
        self.texto_pico.setText(f" {r['fpico']:.2f} Hz")
        self.texto_pico.setPos(r["fpico"], y[r["k"]])
        txt = (f"<b>Frecuencia dominante: {r['fpico']:.2f} Hz</b> (bin {r['k']})<br>"
               f"Amplitud del pico: {r['apico']:.4f} V ({20 * np.log10(max(r['apico'], 1e-9)):.1f} dBV)<br>"
               f"fs = {r['fs']:.2f} Hz · N = {r['n']} · Δf = {r['df']:.3f} Hz · fs/2 = {r['fnyq']:.1f} Hz<br>"
               f"Señal: mín {r['vmin']:.3f} V · máx {r['vmax']:.3f} V · DC {r['vmed']:.3f} V")
        fe = self.sp_fesp.value()
        if fe > 0:
            err = 100 * (r["fpico"] - fe) / fe
            txt += f"<br>f esperada {fe:g} Hz → error {err:+.3f} %"
            if fe > r["fnyq"]:
                fa = dsp.frecuencia_alias(fe, r["fs"])
                txt += (f"<br><span style='color:#c0392b'><b>¡Aliasing!</b> {fe:g} Hz &gt; fs/2: "
                        f"se espera ver {fa:.1f} Hz</span>")
        self.lb_fft.setText(txt)

    def _on_fft_mcu(self, d):
        txt = (f"<b>FFT en el STM32 (CMSIS-DSP):</b> {d['fpico']:.2f} Hz, {d['amp']:.4f} V<br>"
               f"N = {d['n']}, fs = {d['fs']:.1f} Hz, Δf = {d['df']:.3f} Hz")
        if d["ciclos"]:
            txt += f"<br>Cálculo: {d['ciclos']} ciclos = {d['ciclos'] / 96e3:.2f} ms a 96 MHz"
        if self.res_fft is not None:
            txt += f"<br>Diferencia con la FFT del PC: {d['fpico'] - self.res_fft['fpico']:+.2f} Hz"
        self.lb_mcu.setText(txt)

    def _csv_fft(self):
        if self.res_fft is None:
            QMessageBox.information(self, "CSV", "Primero capture un bloque.")
            return
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar bloque y espectro", "fft_bloque.csv", "CSV (*.csv)")
        if not ruta:
            return
        r = self.res_fft
        with open(ruta, "w", newline="") as fh:
            wr = csv.writer(fh)
            wr.writerow([f"# fs={r['fs']}", f"N={r['n']}", f"df={r['df']}", f"fpico={r['fpico']:.3f}",
                         f"apico={r['apico']:.5f}"])
            wr.writerow(["n", "t_s", "raw", "voltios", "f_Hz", "amp_V", "amp_dBV"])
            for i in range(r["n"]):
                fila = [i, f"{r['t'][i]:.6f}", int(self.raw_fft[i]), f"{r['v'][i]:.5f}"]
                if i < len(r["f"]):
                    fila += [f"{r['f'][i]:.3f}", f"{r['amp'][i]:.6f}", f"{r['amp_db'][i]:.2f}"]
                wr.writerow(fila)
        self.statusBar().showMessage(f"Bloque guardado en {ruta}", 5000)

    # ================================================================ log
    def _crear_log(self):
        dock = QDockWidget("Registro de comandos (→ enviado, ← recibido)", self)
        dock.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.RightDockWidgetArea)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 4, 4, 4)
        self.txt_log = QPlainTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMaximumBlockCount(3000)
        self.txt_log.setFont(QFont("Consolas", 9))
        lay.addWidget(self.txt_log)
        h = QHBoxLayout()
        self.le_cmd = QLineEdit()
        self.le_cmd.setPlaceholderText("Comando manual (p. ej. HELP, STATUS, PCF RD 0x21) y Enter")
        self.le_cmd.returnPressed.connect(self._cmd_manual)
        h.addWidget(self.le_cmd, 1)
        self.ch_log_adc = QCheckBox("Mostrar líneas ADC del stream")
        h.addWidget(self.ch_log_adc)
        self.ch_log_data = QCheckBox("Mostrar DATA completo")
        h.addWidget(self.ch_log_data)
        b = QPushButton("Limpiar")
        b.clicked.connect(self.txt_log.clear)
        h.addWidget(b)
        b2 = QPushButton("Guardar log…")
        b2.clicked.connect(self._guardar_log)
        h.addWidget(b2)
        lay.addLayout(h)
        dock.setWidget(w)
        self.addDockWidget(Qt.BottomDockWidgetArea, dock)
        self.dock_log = dock

    def _log(self, dir_, linea):
        if linea.startswith("ADC ") and dir_ == "←" and not self.ch_log_adc.isChecked():
            return
        if linea.startswith("DATA ") and not self.ch_log_data.isChecked():
            p = linea.split(" ", 4)
            linea = " ".join(p[:4]) + f" … ({len(p[4].split()) if len(p) > 4 else 0} valores)"
        color = {"→": "#2980b9", "←": "#27ae60", "!": "#c0392b"}.get(dir_, "#000")
        if linea.startswith("ERR"):
            color = "#c0392b"
        hora = time.strftime("%H:%M:%S")
        self.txt_log.appendHtml(f"<span style='color:#888'>{hora}</span> "
                                f"<span style='color:{color}'><b>{dir_}</b> {linea.replace('<', '&lt;')}</span>")

    def _cmd_manual(self):
        c = self.le_cmd.text().strip()
        if c:
            self._env(c)
            self.le_cmd.clear()

    def _guardar_log(self):
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar log", "log_estacion.txt", "Texto (*.txt)")
        if ruta:
            Path(ruta).write_text(self.txt_log.toPlainText(), encoding="utf-8")

    # ================================================================ menú y configuración
    def _crear_menu(self):
        m = self.menuBar().addMenu("&Archivo")
        a1 = QAction("Guardar configuración…", self)
        a1.setShortcut(QKeySequence.Save)
        a1.triggered.connect(lambda: self._dialogo_config(True))
        a2 = QAction("Cargar configuración…", self)
        a2.setShortcut(QKeySequence.Open)
        a2.triggered.connect(lambda: self._dialogo_config(False))
        a3 = QAction("Salir", self)
        a3.triggered.connect(self.close)
        for a in (a1, a2, a3):
            m.addAction(a)
        mv = self.menuBar().addMenu("&Ver")
        mv.addAction(self.dock_log.toggleViewAction())
        mh = self.menuBar().addMenu("A&yuda")
        ac = QAction("Protocolo de comandos", self)
        ac.triggered.connect(lambda: self._env("HELP"))
        mh.addAction(ac)

    def _dialogo_config(self, guardar):
        if guardar:
            ruta, _ = QFileDialog.getSaveFileName(self, "Guardar configuración", "config_estacion.json", "JSON (*.json)")
            if ruta:
                self.guardar_config(Path(ruta))
        else:
            ruta, _ = QFileDialog.getOpenFileName(self, "Cargar configuración", "", "JSON (*.json)")
            if ruta:
                self.cargar_config(Path(ruta))

    def _config(self) -> dict:
        return {
            "version": 2,
            "puerto": self.cb_puerto.currentData(),
            "pcf": [self.pcf_leds.direccion_txt(), self.pcf_in.direccion_txt()],
            "pcf_modo": [self.pcf_leds.cb_modo.currentIndex(), self.pcf_in.cb_modo.currentIndex()],
            "pcf2_activo": self.pcf_in.isChecked(),
            "pwm": [[p.sp_f.value(), p.sp_d.value(), p.ch_on.isChecked()] for p in (self.pwm1, self.pwm2)],
            "adc": {"canal": self.cb_adc_ch.currentIndex(), "ms": self.sp_adc_ms.value(),
                    "fs": self.sp_adc_fs.value(), "ventana": self.sp_ventana.value()},
            "fft": {"canal": self.cb_fft_ch.currentIndex(), "n": self.cb_n.currentText(),
                    "fs": self.sp_fs.value(), "ventana": self.cb_ventana.currentText(),
                    "escala": self.cb_escala.currentIndex(), "fesp": self.sp_fesp.value()},
        }

    def guardar_config(self, ruta: Path):
        ruta.write_text(json.dumps(self._config(), indent=2), encoding="utf-8")
        self.statusBar().showMessage(f"Configuración guardada en {ruta}", 4000)

    def cargar_config(self, ruta: Path, silencioso=False):
        try:
            c = json.loads(Path(ruta).read_text(encoding="utf-8"))
        except Exception as e:
            if not silencioso:
                QMessageBox.warning(self, "Configuración", f"No se pudo leer: {e}")
            return
        try:
            i = self.cb_puerto.findData(c.get("puerto"))
            if i >= 0:
                self.cb_puerto.setCurrentIndex(i)
            self.pcf_leds.cb_dir.setCurrentText(c["pcf"][0])
            self.pcf_in.cb_dir.setCurrentText(c["pcf"][1])
            if "pcf_modo" in c and c.get("version", 1) >= 2:   # ignora configuraciones antiguas
                for pnl, i in zip((self.pcf_leds, self.pcf_in), c["pcf_modo"]):
                    pnl.cb_modo.blockSignals(True)
                    pnl.cb_modo.setCurrentIndex(i)
                    pnl.cb_modo.blockSignals(False)
                    pnl.mascara = pnl.cb_modo.currentData() if pnl.cb_modo.currentData() is not None else \
                        [0xF0, 0x00, 0xFF][i]
                    pnl._aplicar_mascara_ui()
            if c.get("version", 1) >= 2:
                self.pcf_in.setChecked(bool(c.get("pcf2_activo", False)))
            for p, (fq, d, on) in zip((self.pwm1, self.pwm2), c["pwm"]):
                for wdg, v in ((p.sp_f, fq), (p.sp_d, d)):
                    wdg.blockSignals(True)
                    wdg.setValue(v)
                    wdg.blockSignals(False)
                p.sl_d.setValue(int(d * 10))
                p.ch_on.blockSignals(True)
                p.ch_on.setChecked(on)
                p.ch_on.blockSignals(False)
            a = c["adc"]
            self.cb_adc_ch.setCurrentIndex(a["canal"])
            self.sp_adc_ms.setValue(a["ms"])
            self.sp_adc_fs.setValue(a["fs"])
            self.sp_ventana.setValue(a["ventana"])
            ff = c["fft"]
            self.cb_fft_ch.setCurrentIndex(ff["canal"])
            self.cb_n.setCurrentText(ff["n"])
            self.sp_fs.setValue(ff["fs"])
            self.cb_ventana.setCurrentText(ff["ventana"])
            self.cb_escala.setCurrentIndex(ff["escala"])
            self.sp_fesp.setValue(ff["fesp"])
            if not silencioso:
                self.statusBar().showMessage(f"Configuración cargada de {ruta}", 4000)
        except (KeyError, IndexError, TypeError):
            if not silencioso:
                QMessageBox.warning(self, "Configuración", "Archivo de configuración incompleto.")

    def closeEvent(self, ev):
        try:
            self.guardar_config(CONFIG_DEFECTO)   # recuerda la última configuración
        except OSError:
            pass
        if self.enlace.conectado:
            self.enlace.enviar("ADC STOP")
            QTimer.singleShot(0, self.enlace.cerrar)
            self.enlace.cerrar()
        ev.accept()
