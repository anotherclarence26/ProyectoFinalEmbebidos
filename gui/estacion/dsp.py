"""
dsp.py – Análisis espectral del bloque del ADC (mismos pasos que el firmware).

  1. cuentas -> voltios (Vref = 3,3 V, 12 bits)
  2. quitar componente DC (restar la media)
  3. ventana (Hann o Hamming)
  4. FFT real (np.fft.rfft), N potencia de 2
  5. espectro de amplitud de una cara normalizado:  A[k] = 2|X[k]| / sum(w)
     -> para una senoide pura el pico vale su amplitud en voltios
  6. pico principal (k >= 1) con interpolación parabólica
"""
from __future__ import annotations

import numpy as np

VREF = 3.3
FULL = 4095.0


def a_voltios(raw: np.ndarray) -> np.ndarray:
    return np.asarray(raw, dtype=float) * (VREF / FULL)


def analizar(raw: np.ndarray, fs: float, ventana: str = "hann") -> dict:
    v = a_voltios(raw)
    n = len(v)
    if n < 8 or n & (n - 1):
        raise ValueError("N debe ser potencia de 2")
    x = v - v.mean()
    w = np.hamming(n) if ventana.lower().startswith("hamm") else np.hanning(n)
    X = np.fft.rfft(x * w)
    amp = 2.0 * np.abs(X) / w.sum()
    f = np.fft.rfftfreq(n, d=1.0 / fs)
    k = int(np.argmax(amp[1:]) + 1)
    delta = 0.0
    if 1 < k < len(amp) - 1:
        a, b, c = amp[k - 1], amp[k], amp[k + 1]
        den = a - 2 * b + c
        if abs(den) > 1e-15:
            delta = 0.5 * (a - c) / den
    return dict(
        t=np.arange(n) / fs, v=v, f=f, amp=amp,
        amp_db=20 * np.log10(np.maximum(amp, 1e-9)),
        k=k, fpico=(k + delta) * fs / n, apico=float(amp[k]),
        df=fs / n, fnyq=fs / 2, n=n, fs=fs,
        vmin=float(v.min()), vmax=float(v.max()), vmed=float(v.mean()),
    )


def frecuencia_alias(f: float, fs: float) -> float:
    """Frecuencia aparente de una senoide de f Hz muestreada a fs (plegado)."""
    r = f % fs
    return fs - r if r > fs / 2 else r
