"""
Pruebas automáticas del protocolo contra el firmware (simulado en PC o la placa real).

    python test_protocolo.py /tmp/ttyESTACION      (firmware simulado)
    python test_protocolo.py COM7                  (Black Pill real por USB CDC)

Cada prueba envía un comando y verifica la respuesta. Al final imprime un
resumen; sirve como evidencia en el informe (tabla de pruebas).
"""
import sys
import time
import serial
import numpy as np

PUERTO = sys.argv[1] if len(sys.argv) > 1 else "/tmp/ttyESTACION"
REAL = len(sys.argv) > 2 and sys.argv[2] == "--real"
s = serial.Serial(PUERTO, 115200, timeout=2)
time.sleep(0.2)
s.reset_input_buffer()

resultados = []


def cmd(c, esperar=1.0):
    if c:
        s.write((c + "\n").encode())
    t = time.time()
    while time.time() - t < esperar:
        linea = s.readline().decode(errors="replace").strip()
        if linea and not linea.startswith("ADC "):
            return linea
    return ""


def prueba(nombre, comando, cond, esperar=1.0):
    r = cmd(comando, esperar)
    ok = False
    try:
        ok = bool(cond(r))
    except Exception:
        ok = False
    resultados.append((nombre, comando, r[:70], ok))
    print(f"[{'OK ' if ok else 'FALLA'}] {nombre:32s} {comando:28s} -> {r[:70]}")
    return r


prueba("Ping", "PING", lambda r: r == "OK PONG")
prueba("Identificación", "ID", lambda r: r.startswith("OK ESTACION-BP"))
prueba("Escaneo I2C (dos PCF8574)", "I2C SCAN", lambda r: r.startswith("OK") and "0x20" in r and "0x21" in r)
prueba("Máscara 0x20 (salidas)", "PCF CFG 0x20", lambda r: r == "OK 0x00")
prueba("Máscara 0x21 (entradas)", "PCF CFG 0x21", lambda r: r == "OK 0xFF")
prueba("Escribir PCF 0x20", "PCF WR 0x20 0xA5", lambda r: r == "OK")
prueba("Leer PCF 0x20", "PCF RD 0x20", lambda r: r == "OK 0xA5")
prueba("Escribir un pin (P0 = 0)", "PCF PIN 0x20 0 0", lambda r: r == "OK 0xA4")
prueba("Leer un pin", "PCF GET 0x20 2", lambda r: r == "OK 1")
prueba("Leer entradas 0x21 (un pulsador)", "PCF RD 0x21",
       lambda r: r.startswith("OK 0x") and bin(int(r[3:], 16) & 0x0F).count("1") == 3)
prueba("Entradas protegidas en 0x21", "PCF WR 0x21 0x00", lambda r: r == "OK")
prueba("0x21 sigue en 1 tras escribir 0", "PCF RD 0x21", lambda r: r.startswith("OK 0x") and (int(r[3:], 16) & 0xF0) == 0xF0)
prueba("Modo mixto en un expansor", "PCF CFG 0x20 0xF0", lambda r: r == "OK 0xF0")
prueba("Mixto: P4–P7 forzados a 1", "PCF WR 0x20 0x05", lambda r: r == "OK")
prueba("Mixto: lectura 0xF5", "PCF RD 0x20", lambda r: r == "OK 0xF5")
prueba("Restaurar 0x20 a salidas", "PCF CFG 0x20 0x00", lambda r: r == "OK 0x00")
prueba("PCF dirección sin equipo", "PCF RD 0x27", lambda r: r == "ERR I2C_NACK 0x27")
prueba("PCF dirección inválida", "PCF RD 0x50", lambda r: r == "ERR DIRECCION")
prueba("PCF valor inválido", "PCF WR 0x20 0x1FF", lambda r: r == "ERR VALOR")
prueba("Salida 1 ON", "OUT 1 ON", lambda r: r == "OK 1 ON")
prueba("Salida 2 TOGGLE", "OUT 2 TOGGLE", lambda r: r == "OK 2 ON")
prueba("Salida 2 TOGGLE otra vez", "OUT 2 TOGGLE", lambda r: r == "OK 2 OFF")
prueba("Estado salidas", "OUT STATUS", lambda r: r == "OK 1 ON 2 OFF")
prueba("PWM1 frecuencia y duty", "PWM 1 FREQ 1000 DUTY 50",
       lambda r: r.startswith("OK 1 FREQ 1000.000 DUTY 50.00"))
prueba("PWM1 2,5 kHz 25 %", "PWM 1 FREQ 2500 DUTY 25", lambda r: "FREQ 2500.000 DUTY 25.00" in r)
prueba("PWM2 20 kHz", "PWM 2 FREQ 20000 DUTY 75", lambda r: "FREQ 20000.000 DUTY 75.00" in r)
prueba("PWM2 1 Hz (PSC alto)", "PWM 2 FREQ 1 DUTY 10", lambda r: "FREQ 1.000" in r)
prueba("PWM duty fuera de rango", "PWM 1 DUTY 150", lambda r: r == "ERR RANGO_DUTY")
prueba("PWM frecuencia fuera rango", "PWM 1 FREQ 0", lambda r: r == "ERR RANGO_FREQ")
prueba("Comando SERVO ya no existe", "SERVO 90", lambda r: r == "ERR CMD_DESCONOCIDO")
prueba("ADC lectura canal 0", "ADC RD 0", lambda r: r.startswith("OK ") and len(r.split()) == 3)
prueba("ADC lectura ambos", "ADC RD ALL", lambda r: len(r.split()) == 5)
prueba("ADC canal inválido", "ADC RD 5", lambda r: r == "ERR CANAL")
prueba("ADC frecuencia muestreo", "ADC FS 2000", lambda r: r == "OK 2000.000")
prueba("Comando desconocido", "HOLA", lambda r: r == "ERR CMD_DESCONOCIDO")
prueba("Argumentos inválidos", "OUT 3 ON", lambda r: r == "ERR ARGS")
prueba("Bloque N no potencia de 2", "ADC BLOCK 0 500 10000", lambda r: r == "ERR N_POT2")
prueba("Línea demasiado larga", "X" * 150, lambda r: r == "ERR LINEA_LARGA")
prueba("Minúsculas aceptadas", "ping", lambda r: r == "OK PONG")

# ---- Stream ----
s.write(b"ADC STREAM ALL 20\n")
t = time.time()
lineas = []
while time.time() - t < 1.0:
    l = s.readline().decode().strip()
    if l.startswith("ADC "):
        lineas.append(l)
s.write(b"ADC STOP\n")
time.sleep(0.2)
s.reset_input_buffer()
ok = 70 <= len(lineas) <= 110      # 2 canales x 50 Hz durante 1 s
resultados.append(("Stream ADC 20 ms (ambos)", "ADC STREAM ALL 20", f"{len(lineas)} líneas/s", ok))
print(f"[{'OK ' if ok else 'FALLA'}] Stream ADC: {len(lineas)} líneas en 1 s, ej: {lineas[:2]}")

# ---- Bloque + FFT en el PC ----
N, FS = 1024, 10000.0
r0 = cmd(f"ADC BLOCK 0 {N} {int(FS)}", esperar=3)
r = cmd("", esperar=3) if r0 == "OK BLOCK" else r0
p = r.split()
vals = np.array([int(x) for x in p[4:]], dtype=float)
ok = r0 == "OK BLOCK" and p[0] == "DATA" and int(p[1]) == N and len(vals) == N
resultados.append(("Bloque 1024 muestras a 10 kHz", f"ADC BLOCK 0 {N} {int(FS)}", f"{p[0]} {p[1]} {p[2]} ... ({len(vals)} valores)", ok))
print(f"[{'OK ' if ok else 'FALLA'}] Bloque DATA: N={len(vals)} fs={p[2]}")
v = vals * 3.3 / 4095
v = v - v.mean()
w = np.hanning(N)
X = np.abs(np.fft.rfft(v * w))
k = int(np.argmax(X[1:]) + 1)
fpc = k * FS / N
amp = 2 * X[k] / w.sum()
print(f"      FFT en PC: f pico = {fpc:.1f} Hz (bin {k}), amplitud = {amp:.3f} V, df = {FS/N:.2f} Hz")

# ---- FFT en el STM32 (CMSIS-DSP) ----
prueba("FFT aceptada", f"FFT 0 {N} {int(FS)}", lambda r: r == "OK FFT", esperar=3)
r = prueba("FFT en el STM32 (CMSIS-DSP)", "", lambda r: r.startswith("FFT 0 1024"), esperar=3)
if r.startswith("FFT"):
    q = r.split()
    print(f"      FFT en MCU: f pico = {q[5]} Hz, amplitud = {q[6]} V, df = {q[4]} Hz, ciclos = {q[8]}")

prueba("Estado general", "STATUS", lambda r: r.startswith("OK FS"))

print()
total = len(resultados)
bien = sum(1 for x in resultados if x[3])
print(f"RESUMEN: {bien}/{total} pruebas correctas")
s.close()
sys.exit(0 if bien == total else 1)
