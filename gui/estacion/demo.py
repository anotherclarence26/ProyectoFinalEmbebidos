"""
demo.py – Dispositivo simulado en Python (puerto "DEMO" de la GUI).

Responde con el MISMO protocolo que el firmware para practicar la GUI
sin la placa. Señal del canal 0: 1,65 V + 1 V·sen(2π·f0·t) + 0,25 V·sen(2π·3f0·t);
canal 1: variación lenta. f0 = 1000 Hz (cámbiela con "DEMO F0 <hz>").
"""
from __future__ import annotations

import math
import queue
import random
import threading
import time


class DispositivoDemo:
    def __init__(self):
        self._rx = queue.Queue()
        self._buf = b""
        self._t0 = time.monotonic()
        self.dtr = True
        self.f0 = 1000.0
        self.fs = 1000.0
        self.pcf = {0x20: 0xFF, 0x21: 0xFF}     # 0x20 salidas (LEDs), 0x21 entradas
        self.mascara = {0x20: 0x00, 0x21: 0xFF}
        self.out = [False, False]
        self.pwm = [[1000.0, 50.0, True], [2000.0, 25.0, True]]
        self.stream = None          # (canal, ms)
        self._vivo = True
        self._hilo = threading.Thread(target=self._tarea, daemon=True)
        self._hilo.start()

    # ---- interfaz tipo pyserial ----
    @property
    def in_waiting(self):
        return self._rx.qsize()

    def read(self, n=1):
        out = b""
        try:
            out += self._rx.get(timeout=0.1)
            while not self._rx.empty() and len(out) < 65536:
                out += self._rx.get_nowait()
        except queue.Empty:
            pass
        return out

    def reset_input_buffer(self):
        while not self._rx.empty():
            self._rx.get_nowait()

    def close(self):
        self._vivo = False

    def write(self, data: bytes):
        self._buf += data
        while b"\n" in self._buf:
            linea, self._buf = self._buf.split(b"\n", 1)
            self._procesar(linea.decode(errors="replace").strip())
        return len(data)

    # ---- utilidades ----
    def _tx(self, s: str):
        self._rx.put((s + "\n").encode())

    def _t(self):
        return time.monotonic() - self._t0

    def _senal(self, ch: int, t: float) -> int:
        if ch == 0:
            v = 1.65 + math.sin(2 * math.pi * self.f0 * t) + 0.25 * math.sin(2 * math.pi * 3 * self.f0 * t)
        else:
            v = 1.2 + 0.2 * math.sin(2 * math.pi * 0.2 * t)
        v += random.gauss(0, 0.004)
        return max(0, min(4095, round(v / 3.3 * 4095)))

    def _tarea(self):
        prox = time.monotonic()
        while self._vivo:
            if self.stream:
                ch, ms = self.stream
                ahora = time.monotonic()
                if ahora >= prox:
                    prox = ahora + ms / 1000.0
                    t = self._t()
                    for c in ([0, 1] if ch == 2 else [ch]):
                        # promedio del periodo (como el firmware): suaviza la señal rápida
                        raw = sum(self._senal(c, t - i / self.fs) for i in range(max(1, int(self.fs * ms / 1000)))) \
                            / max(1, int(self.fs * ms / 1000))
                        raw = int(round(raw))
                        self._tx(f"ADC {c} {raw} {raw * 3.3 / 4095:.3f} {int(t * 1000)}")
            time.sleep(0.001)

    # ---- intérprete (mismo formato que usb_cmd.cpp) ----
    def _procesar(self, linea: str):
        if not linea:
            return
        if len(linea) > 95:
            return self._tx("ERR LINEA_LARGA")
        tk = linea.upper().split()
        c = tk[0]
        try:
            if c == "PING":
                self._tx("OK PONG")
            elif c == "ID":
                self._tx("OK ESTACION-BP 1.0 STM32F4 DEMO")
            elif c == "STATUS":
                self._tx(f"OK FS {self.fs:.3f} STREAM {'ON' if self.stream else 'OFF'}")
            elif c == "DEMO" and tk[1] == "F0":
                self.f0 = float(tk[2])
                self._tx("OK")
            elif c == "I2C" and tk[1] == "SCAN":
                self._tx("OK " + " ".join(f"0x{a:02X}" for a in sorted(self.pcf)))
            elif c == "PCF":
                a = int(tk[2], 0)
                if not (0x20 <= a <= 0x27 or 0x38 <= a <= 0x3F):
                    return self._tx("ERR DIRECCION")
                if a not in self.pcf:
                    return self._tx(f"ERR I2C_NACK 0x{a:02X}")
                m = self.mascara.get(a, 0)
                if tk[1] == "WR":
                    v = int(tk[3], 0)
                    if v > 0xFF:
                        return self._tx("ERR VALOR")
                    self.pcf[a] = v | m
                    self._tx("OK")
                elif tk[1] == "RD":
                    v = self.pcf[a]
                    if a == 0x21:     # un pulsador "presionado" que cambia cada 2 s
                        v &= ~(1 << (int(self._t() / 2) % 4)) & 0xFF
                    self._tx(f"OK 0x{v:02X}")
                elif tk[1] == "PIN":
                    p, b = int(tk[3]), int(tk[4])
                    self.pcf[a] = ((self.pcf[a] | (1 << p)) if b else (self.pcf[a] & ~(1 << p))) | m
                    self._tx(f"OK 0x{self.pcf[a]:02X}")
                elif tk[1] == "GET":
                    self._tx(f"OK {self.pcf[a] >> int(tk[3]) & 1}")
                elif tk[1] == "CFG":
                    if len(tk) == 4:
                        self.mascara[a] = int(tk[3], 0) & 0xFF
                        self.pcf[a] |= self.mascara[a]
                    self._tx(f"OK 0x{self.mascara.get(a, 0):02X}")
                elif tk[1] == "TEST":
                    self._tx("OK")
                else:
                    self._tx("ERR ARGS")
            elif c == "OUT":
                if tk[1] == "STATUS":
                    return self._tx(f"OK 1 {'ON' if self.out[0] else 'OFF'} 2 {'ON' if self.out[1] else 'OFF'}")
                n = int(tk[1])
                if n not in (1, 2):
                    return self._tx("ERR ARGS")
                a = tk[2]
                if a == "ON":
                    self.out[n - 1] = True
                elif a == "OFF":
                    self.out[n - 1] = False
                elif a == "TOGGLE":
                    self.out[n - 1] = not self.out[n - 1]
                self._tx(f"OK {n} {'ON' if self.out[n - 1] else 'OFF'}")
            elif c == "PWM":
                n = int(tk[1])
                p = self.pwm[n - 1]
                i = 2
                while i < len(tk):
                    if tk[i] == "FREQ":
                        f = float(tk[i + 1])
                        if not 1 <= f <= 100000:
                            return self._tx("ERR RANGO_FREQ")
                        p[0] = f
                        i += 2
                    elif tk[i] == "DUTY":
                        d = float(tk[i + 1])
                        if not 0 <= d <= 100:
                            return self._tx("ERR RANGO_DUTY")
                        p[1] = d
                        i += 2
                    elif tk[i] in ("ON", "OFF"):
                        p[2] = tk[i] == "ON"
                        i += 1
                    else:
                        i += 1
                self._tx(f"OK {n} FREQ {p[0]:.3f} DUTY {p[1]:.2f} {'ON' if p[2] else 'OFF'}")
            elif c == "ADC":
                s = tk[1]
                if s == "RD":
                    if tk[2] == "ALL":
                        a, b = self._senal(0, self._t()), self._senal(1, self._t())
                        return self._tx(f"OK {a} {a * 3.3 / 4095:.3f} {b} {b * 3.3 / 4095:.3f}")
                    ch = int(tk[2])
                    if ch not in (0, 1):
                        return self._tx("ERR CANAL")
                    r = self._senal(ch, self._t())
                    self._tx(f"OK {r} {r * 3.3 / 4095:.3f}")
                elif s == "FS":
                    self.fs = float(tk[2])
                    self._tx(f"OK {self.fs:.3f}")
                elif s == "STREAM":
                    ch = 2 if tk[2] == "ALL" else int(tk[2])
                    self.stream = (ch, max(1, int(tk[3])))
                    self._tx("OK")
                elif s == "STOP":
                    self.stream = None
                    self._tx("OK")
                elif s == "BLOCK":
                    ch, n, fs = int(tk[2]), int(tk[3]), float(tk[4])
                    if n & (n - 1) or not 64 <= n <= 2048:
                        return self._tx("ERR N_POT2")
                    self.fs = fs
                    self._tx("OK BLOCK")
                    t0 = self._t()
                    vals = " ".join(str(self._senal(ch, t0 + i / fs)) for i in range(n))
                    threading.Timer(n / fs, lambda: self._tx(f"DATA {n} {fs:.3f} {ch} {vals}")).start()
                else:
                    self._tx("ERR ARGS")
            elif c == "FFT":
                import numpy as np
                from .dsp import analizar
                ch, n, fs = int(tk[1]), int(tk[2]), float(tk[3])
                self._tx("OK FFT")
                raw = np.array([self._senal(ch, i / fs) for i in range(n)])
                r = analizar(raw, fs)
                self._tx(f"FFT {ch} {n} {fs:.3f} {fs / n:.4f} {r['fpico']:.3f} {r['apico']:.4f} {fs / 2:.3f} 0")
            else:
                self._tx("ERR CMD_DESCONOCIDO")
        except (IndexError, ValueError):
            self._tx("ERR ARGS")
