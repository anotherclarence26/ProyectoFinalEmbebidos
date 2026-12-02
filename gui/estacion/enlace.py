"""
enlace.py – Comunicación con la estación (USB CDC, UART o demo).

* Un hilo lector lee líneas del puerto y las pasa al hilo de la GUI con
  una señal Qt (thread-safe). La GUI nunca se bloquea esperando datos.
* Cola FIFO de comandos pendientes: cada línea "OK ..." o "ERR ..." responde
  al comando más antiguo sin respuesta (el firmware procesa en orden).
* Las líneas asíncronas se despachan por prefijo:
      "ADC ..."  -> muestra del envío continuo
      "DATA ..." -> bloque de muestras (después de "OK BLOCK")
      "FFT ..."  -> resultado de la FFT del STM32 (después de "OK FFT")
      "EVT ..."  -> eventos (p. ej. EVT TIMEOUT_ADC)
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Optional

import serial
import serial.tools.list_ports
from PySide6.QtCore import QObject, QTimer, Signal


@dataclass
class Pendiente:
    comando: str
    callback: Optional[Callable[[str], None]]
    t_envio: float = field(default_factory=time.monotonic)
    timeout: float = 2.0


def listar_puertos() -> list[tuple[str, str]]:
    """[(dispositivo, descripción)] – marca la Black Pill (VID 0483 / PID 5740)."""
    res = []
    for p in serial.tools.list_ports.comports():
        desc = p.description or ""
        if p.vid == 0x0483 and p.pid == 0x5740:
            desc = "★ STM32 Virtual ComPort (Black Pill) – " + desc
        res.append((p.device, desc))
    return res


class Enlace(QObject):
    linea_rx = Signal(str)          # toda línea recibida (para el log)
    linea_tx = Signal(str)          # toda línea enviada (para el log)
    estado = Signal(bool, str)      # conectado?, texto
    muestra_adc = Signal(int, int, float, float)   # canal, raw, volts, t[s]
    bloque = Signal(int, float, int, object)       # N, fs, canal, np.ndarray(raw)
    fft_mcu = Signal(dict)
    evento = Signal(str)
    error = Signal(str)             # respuestas ERR y fallos de comunicación
    _rx_interno = Signal(str)
    _caida = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ser = None
        self._hilo: Optional[threading.Thread] = None
        self._corriendo = False
        self._lock_tx = threading.Lock()
        self.pendientes: deque[Pendiente] = deque()
        self.conectado = False
        self.nombre = ""
        self._rx_interno.connect(self._procesar_linea)
        self._caida.connect(self._on_caida)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._revisar_timeouts)
        self._timer.start(200)

    # ------------------------------------------------------------------ conexión
    def abrir(self, puerto: str, baudios: int = 115200) -> bool:
        self.cerrar()
        try:
            if puerto == "DEMO":
                from .demo import DispositivoDemo
                self._ser = DispositivoDemo()
            else:
                self._ser = serial.Serial(puerto, baudios, timeout=0.1, write_timeout=1.0)
                try:
                    self._ser.dtr = True  # algunas pilas CDC solo envían con DTR activo
                except (OSError, serial.SerialException):
                    pass                  # pseudo-terminales / puertos virtuales sin DTR
            time.sleep(0.05)
            self._ser.reset_input_buffer()
        except Exception as e:      # puerto ocupado, inexistente, permisos...
            self._ser = None
            self.estado.emit(False, f"No se pudo abrir {puerto}: {e}")
            self.error.emit(f"No se pudo abrir {puerto}: {e}")
            return False
        self.nombre = puerto
        self._corriendo = True
        self._hilo = threading.Thread(target=self._lector, daemon=True)
        self._hilo.start()
        self.conectado = True
        self.estado.emit(True, f"Conectado a {puerto}")
        return True

    def cerrar(self):
        self._corriendo = False
        if self._hilo and self._hilo.is_alive():
            self._hilo.join(timeout=0.5)
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:
                pass
        self._ser = None
        self.pendientes.clear()
        if self.conectado:
            self.conectado = False
            self.estado.emit(False, "Desconectado")

    # ------------------------------------------------------------------ envío
    def enviar(self, comando: str, callback: Optional[Callable[[str], None]] = None,
               timeout: float = 2.0) -> bool:
        if not self.conectado or self._ser is None:
            self.error.emit("No hay conexión: seleccione un puerto y pulse Conectar")
            return False
        try:
            with self._lock_tx:
                self._ser.write((comando.strip() + "\n").encode("ascii", errors="replace"))
        except Exception as e:
            self._caida.emit(f"Error al escribir: {e}")
            return False
        self.pendientes.append(Pendiente(comando, callback, timeout=timeout))
        self.linea_tx.emit(comando)
        return True

    # ------------------------------------------------------------------ recepción
    def _lector(self):
        buf = b""
        while self._corriendo:
            try:
                datos = self._ser.read(self._ser.in_waiting or 1)
            except Exception as e:      # cable desconectado, etc.
                if self._corriendo:
                    self._caida.emit(f"Se perdió la conexión: {e}")
                return
            if not datos:
                continue
            buf += datos
            while b"\n" in buf:
                linea, buf = buf.split(b"\n", 1)
                texto = linea.decode("ascii", errors="replace").strip()
                if texto:
                    self._rx_interno.emit(texto)

    def _on_caida(self, msg: str):
        self.error.emit(msg)
        self.cerrar()

    def _procesar_linea(self, linea: str):
        self.linea_rx.emit(linea)
        cab = linea.split(" ", 1)[0]
        if cab in ("OK", "ERR"):
            if self.pendientes:
                p = self.pendientes.popleft()
                if cab == "ERR":
                    self.error.emit(f"{p.comando} → {linea}")
                if p.callback:
                    try:
                        p.callback(linea)
                    except Exception as e:
                        self.error.emit(f"Respuesta inesperada a '{p.comando}': {linea} ({e})")
            elif cab == "ERR":
                self.error.emit(linea)
        elif cab == "ADC":
            p = linea.split()
            try:
                self.muestra_adc.emit(int(p[1]), int(p[2]), float(p[3]), int(p[4]) / 1000.0)
            except (IndexError, ValueError):
                pass
        elif cab == "DATA":
            import numpy as np
            p = linea.split()
            try:
                n, fs, ch = int(p[1]), float(p[2]), int(p[3])
                vals = np.array(p[4:], dtype=float)
                if len(vals) != n:
                    self.error.emit(f"Bloque incompleto: {len(vals)} de {n} muestras")
                    return
                self.bloque.emit(n, fs, ch, vals)
            except (IndexError, ValueError) as e:
                self.error.emit(f"Bloque DATA mal formado: {e}")
        elif cab == "FFT":
            p = linea.split()
            try:
                self.fft_mcu.emit(dict(canal=int(p[1]), n=int(p[2]), fs=float(p[3]), df=float(p[4]),
                                       fpico=float(p[5]), amp=float(p[6]), fmax=float(p[7]),
                                       ciclos=int(p[8])))
            except (IndexError, ValueError):
                self.error.emit(f"Línea FFT mal formada: {linea}")
        elif cab == "EVT":
            self.evento.emit(linea)
            if "TIMEOUT" in linea or "ERROR" in linea:
                self.error.emit(linea)

    def _revisar_timeouts(self):
        ahora = time.monotonic()
        while self.pendientes and ahora - self.pendientes[0].t_envio > self.pendientes[0].timeout:
            p = self.pendientes.popleft()
            self.error.emit(f"Sin respuesta a '{p.comando}' (timeout {p.timeout:.1f} s)")
