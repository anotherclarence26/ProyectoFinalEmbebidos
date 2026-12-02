"""Validación de la FFT (PC y STM32) para varias frecuencias. Uso: python validar_fft.py <puerto> <f0>"""
import sys, time, serial, numpy as np
sys.path.insert(0, "../../gui")
from estacion.dsp import analizar, frecuencia_alias
puerto, f0 = sys.argv[1], float(sys.argv[2])
casos = [(float(a), int(b)) for a, b in (c.split(":") for c in sys.argv[3:])]
s = serial.Serial(puerto, 115200, timeout=3); time.sleep(0.2); s.reset_input_buffer()
def lee():
    while True:
        l = s.readline().decode().strip()
        if l and not l.startswith("ADC "): return l
for fs, n in casos:
    s.write(f"ADC BLOCK 0 {n} {fs:g}\n".encode()); assert lee() == "OK BLOCK"
    p = lee().split(); raw = np.array(p[4:], float)
    r = analizar(raw, fs)
    s.write(f"FFT 0 {n} {fs:g}\n".encode()); assert lee() == "OK FFT"
    q = lee().split()
    esperado = frecuencia_alias(f0, fs)
    print(f"{f0:.0f};{fs:.0f};{n};{fs/n:.3f};{esperado:.1f};{r['fpico']:.2f};{float(q[5]):.2f};"
          f"{100*(r['fpico']-esperado)/esperado:+.3f};{r['apico']:.3f}")
