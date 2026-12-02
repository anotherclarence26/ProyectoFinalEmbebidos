"""
Genera docs/esquema_conexiones.svg: esquema de conexión de la estación
(Black Pill + 2 PCF8574 + 2 potenciómetros + 2 PWM + 2 salidas digitales).
    python gen_esquema.py
"""
from pathlib import Path

W, H = 1500, 1040
s = []
FONT = "DejaVu Sans, Arial, sans-serif"
ROJO, NEGRO, AZUL, VERDE, NAR, MOR, GRIS = "#c0392b", "#222", "#1f6fb2", "#178a4a", "#d35400", "#7d3c98", "#666"


def t(x, y, txt, size=13, anchor="start", color=NEGRO, bold=False, italic=False):
    w = "bold" if bold else "normal"
    st = "italic" if italic else "normal"
    s.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" text-anchor="{anchor}" '
             f'fill="{color}" font-weight="{w}" font-style="{st}">{txt}</text>')


def l(pts, color=NEGRO, w=2, dash=None):
    d = " ".join(f"{x},{y}" for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ""
    s.append(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{w}"{da} stroke-linejoin="round"/>')


def dot(x, y, c=NEGRO):
    s.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{c}"/>')


def rect(x, y, w, h, fill="#fff", stroke=NEGRO, sw=2, rx=6):
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def res_h(x, y, label, color=NEGRO, largo=60):
    """Resistencia horizontal (IEC) de x a x+largo."""
    l([(x, y), (x + 15, y)], color)
    rect(x + 15, y - 7, largo - 30, 14, "#fff", color, 2, 1)
    l([(x + largo - 15, y), (x + largo, y)], color)
    t(x + largo / 2, y - 11, label, 11, "middle")


def res_v(x, y, label, color=NEGRO, largo=60, lado="right"):
    l([(x, y), (x, y + 15)], color)
    rect(x - 7, y + 15, 14, largo - 30, "#fff", color, 2, 1)
    l([(x, y + largo - 15), (x, y + largo)], color)
    if lado == "right":
        t(x + 11, y + largo / 2 + 4, label, 11)
    else:
        t(x - 11, y + largo / 2 + 4, label, 11, "end")


def gnd(x, y):
    l([(x, y), (x, y + 8)])
    l([(x - 10, y + 8), (x + 10, y + 8)])
    l([(x - 6, y + 12), (x + 6, y + 12)])
    l([(x - 2, y + 16), (x + 2, y + 16)])


def vcc(x, y, txt="3V3", c=ROJO):
    l([(x, y), (x, y - 10)], c)
    l([(x - 9, y - 10), (x + 9, y - 10)], c, 3)
    t(x, y - 15, txt, 11, "middle", c, True)


def led_v(x, y, color="#f1c40f", lab=None):
    """LED vertical apuntando hacia abajo (ánodo arriba), alto 30."""
    s.append(f'<polygon points="{x - 9},{y} {x + 9},{y} {x},{y + 16}" fill="{color}" stroke="{NEGRO}" stroke-width="1.5"/>')
    l([(x - 9, y + 16), (x + 9, y + 16)], NEGRO, 2)
    l([(x + 10, y + 2), (x + 17, y - 5)], NEGRO, 1.2)
    l([(x + 13, y + 7), (x + 20, y)], NEGRO, 1.2)
    if lab:
        t(x - 12, y + 12, lab, 10, "end")


def boton_v(x, y):
    """Pulsador vertical de y a y+34."""
    l([(x, y), (x, y + 10)])
    l([(x, y + 24), (x, y + 34)])
    dot(x, y + 10)
    dot(x, y + 24)
    l([(x - 10, y + 6), (x - 10, y + 28)], NEGRO, 1.5)
    l([(x - 10, y + 17), (x - 18, y + 17)], NEGRO, 1.5)
    l([(x - 18, y + 12), (x - 18, y + 22)], NEGRO, 1.5)


# ------------------------------------------------------------------ fondo y título
s.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
t(W / 2, 34, "Estación de adquisición y control – Esquema de conexiones", 22, "middle", bold=True)
t(W / 2, 58, "STM32F411CEU6 Black Pill · USB CDC · 2×PCF8574 (I2C, 0x20 y 0x21) · ADC 2 canales · 2 PWM · 2 salidas digitales · "
           "Lógica de 3,3 V en todo el sistema", 13, "middle", GRIS)

# ------------------------------------------------------------------ Black Pill
BX, BY, BW, BH = 560, 120, 260, 640
rect(BX, BY, BW, BH, "#1d2a3a", "#0d141d", 3, 12)
t(BX + BW / 2, 392, "STM32F411CEU6", 18, "middle", "#fff", True)
t(BX + BW / 2, 414, "WeAct Black Pill v3", 12, "middle", "#c9d6e3")
t(BX + BW / 2, 432, "HSE 25 MHz · SYSCLK 96 MHz", 11, "middle", "#c9d6e3")
rect(BX + 85, BY + BH - 20, 90, 36, "#9aa5b1", "#555", 2, 6)
t(BX + BW / 2, BY + BH + 6, "USB-C", 12, "middle", NEGRO, True)

izq = {  # pin: (y, etiqueta interna)
    "PA1": (190, "ADC1_IN1 · canal 0"),
    "PA4": (330, "ADC1_IN4 · canal 1"),
    "PA5": (470, "TIM2_CH1 · PWM1"),
    "PA8": (590, "TIM1_CH1 · PWM2"),
}
der = {
    "3V3": (160, ""),
    "5V": (195, "VBUS"),
    "PB6": (260, "I2C1_SCL"),
    "PB7": (300, "I2C1_SDA"),
    "PB12": (560, "GPIO · OUT2"),
    "PC13": (630, "GPIO · OUT1 (LED placa)"),
    "GND": (720, "GND"),
}
for p, (y, lab) in izq.items():
    l([(BX - 30, y), (BX, y)], NEGRO, 3)
    t(BX + 10, y + 4, f"{p}", 13, "start", "#fff", True)
    t(BX + 52, y + 4, lab, 10, "start", "#c9d6e3")
for p, (y, lab) in der.items():
    l([(BX + BW, y), (BX + BW + 30, y)], NEGRO, 3)
    t(BX + BW - 10, y + 4, p, 13, "end", "#fff", True)
    t(BX + BW - 52 - (8 if len(p) > 3 else 0), y + 4, lab, 10, "end", "#c9d6e3")
# LED integrado en PC13
t(BX + BW - 10, 650, "LED azul integrado: se enciende con PC13 = 0", 9, "end", "#f1c40f", italic=True)

# USB al PC
l([(BX + 130, BY + BH + 16), (BX + 130, 800)], GRIS, 3)
rect(BX + 60, 800, 140, 50, "#ecf0f1", GRIS, 2)
t(BX + 130, 822, "PC – GUI Python", 12, "middle", NEGRO, True)
t(BX + 130, 840, "USB CDC (COMx)", 11, "middle", GRIS)

# ------------------------------------------------------------------ entradas analógicas (izquierda)
def potenciometro(x0, ytop, color, destino_y, etiqueta):
    vcc(x0, ytop)
    res_v(x0, ytop, "", NEGRO, 80)
    t(x0 - 12, ytop + 45, etiqueta, 11, "end")
    gnd(x0, ytop + 80)
    s.append(f'<polygon points="{x0 + 10},{ytop + 40} {x0 + 24},{ytop + 33} {x0 + 24},{ytop + 47}" fill="{NEGRO}"/>')
    return (x0 + 24, ytop + 40)


def condensador(x, y):
    l([(x, y), (x, y + 25)], NAR)
    l([(x - 12, y + 25), (x + 12, y + 25)], NEGRO, 2.5)
    l([(x - 12, y + 32), (x + 12, y + 32)], NEGRO, 2.5)
    l([(x, y + 32), (x, y + 42)])
    gnd(x, y + 42)
    t(x + 18, y + 32, "100 nF", 10)
    dot(x, y, NAR)


# Canal 0: potenciómetro 1, o señal de prueba para la FFT (J1)
rect(40, 110, 470, 195, "#fdf6ec", "#e0c9a6", 1.5, 8)
t(52, 130, "Canal 0 (PA1): potenciómetro 1 o señal de prueba de la FFT", 13, "start", NAR, True)
cx, cy = potenciometro(120, 160, NAR, 190, "POT 10 kΩ")
l([(cx, cy), (300, cy)], NAR)
dot(300, cy, NAR)
l([(300, cy), (330, 190)], NAR, 2)
dot(345, 190, NAR)
t(300, cy + 20, "J1", 11, "middle", NAR, True)
l([(345, 190), (BX - 30, 190)], NAR)
rect(140, 250, 150, 44, "#fff", NAR, 1.5, 4)
t(215, 268, "PA5 (PWM1) con un cable", 10, "middle", NAR, True)
t(215, 284, "o generador (1,65 V ± 1 V)", 10, "middle", GRIS)
l([(290, 272), (300, 272)], NAR)
res_h(300, 272, "1 kΩ", NAR, 45)
l([(345, 272), (345, 190)], NAR)
s.append(f'<circle cx="345" cy="190" r="5" fill="none" stroke="{NAR}" stroke-width="2"/>')
condensador(470, 190)

# Canal 1: potenciómetro 2
rect(40, 312, 470, 140, "#eef6fb", "#a9cce3", 1.5, 8)
t(52, 330, "Canal 1 (PA4): potenciómetro 2", 13, "start", AZUL, True)
cx, cy = potenciometro(120, 362, AZUL, 330, "POT 10 kΩ")
l([(cx, cy), (BX - 30, cy)], AZUL)
l([(BX - 30, cy), (BX - 30, 330)], AZUL)
condensador(470, cy)

# ------------------------------------------------------------------ PWM (izquierda)
rect(40, 462, 470, 108, "#f6f0fa", "#c39bd3", 1.5, 8)
t(52, 480, "PWM1 (PA5, TIM2): LED + sonda del osciloscopio", 13, "start", MOR, True)
l([(BX - 30, 470), (BX - 30, 505), (330, 505)], MOR)
res_h(270, 505, "330 Ω", MOR, 60)
l([(270, 505), (230, 505), (230, 512)], MOR)
led_v(230, 512, "#e74c3c")
l([(230, 528), (230, 538)])
gnd(230, 538)
dot(400, 505, MOR)
l([(400, 505), (400, 540)], MOR, 1.5, "5,4")
t(408, 545, "Osciloscopio CH1", 10, "start", GRIS)

rect(40, 580, 470, 75, "#f6f0fa", "#c39bd3", 1.5, 8)
t(52, 600, "PWM2 (PA8, TIM1): segundo canal, sonda del osciloscopio", 13, "start", MOR, True)
l([(BX - 30, 590), (BX - 30, 625), (330, 625)], MOR)
l([(330, 625), (330, 645)], MOR, 1.5, "5,4")
t(320, 645, "Osciloscopio CH2 (sin componentes)", 10, "end", GRIS)

# ------------------------------------------------------------------ bus I2C (derecha)
SCL_Y, SDA_Y = 260, 300
XR = BX + BW + 30
l([(XR, SCL_Y), (1470, SCL_Y)], AZUL, 2.5)
l([(XR, SDA_Y), (1470, SDA_Y)], VERDE, 2.5)
t(1468, SCL_Y - 6, "SCL", 12, "end", AZUL, True)
t(1468, SDA_Y - 6, "SDA", 12, "end", VERDE, True)
l([(XR, 160), (1470, 160)], ROJO, 2)
t(1468, 154, "+3V3", 12, "end", ROJO, True)
for xp_, y_bus, c in ((900, SCL_Y, AZUL), (950, SDA_Y, VERDE)):
    dot(xp_, 160, ROJO)
    res_v(xp_, 160, "R_PU", NEGRO, y_bus - 160, "right")
    dot(xp_, y_bus, c)
t(925, 340, "Pull-ups del bus I2C a 3,3 V: ya vienen en los", 10, "middle", GRIS, italic=True)
t(925, 353, "módulos PCF8574 (no hay que añadirlas)", 10, "middle", GRIS, italic=True)


def modulo_pcf(px0, py0, titulo, direc, apines):
    rect(px0, py0, 250, 150, "#eafaf1", VERDE, 2, 8)
    t(px0 + 125, py0 + 22, titulo, 13, "middle", VERDE, True)
    t(px0 + 125, py0 + 40, f"dirección {direc}", 12, "middle", NEGRO, True)
    t(px0 + 125, py0 + 58, apines, 10, "middle", GRIS)
    t(px0 + 125, py0 + 76, "VCC = 3,3 V · GND común · INT sin usar", 10, "middle", GRIS)
    for dx, c, yb, nom in ((90, AZUL, SCL_Y, "SCL"), (170, VERDE, SDA_Y, "SDA")):
        l([(px0 + dx, py0), (px0 + dx, yb)], c, 2)
        dot(px0 + dx, yb, c)
        t(px0 + dx, py0 - 6, nom, 9, "middle", c)
    xs = [px0 + 20 + i * 30 for i in range(8)]
    for i, x in enumerate(xs):
        l([(x, py0 + 150), (x, py0 + 170)])
        t(x, py0 + 140, f"P{i}", 9, "middle")
    return xs


py0 = 400
# PCF8574 #1 (0x20): salidas
xs = modulo_pcf(955, py0, "PCF8574 #1 – salidas", "0x20", "A2 A1 A0 = GND GND GND")
for i in range(2):          # P0 y P1 con LED (P2–P7 libres)
    x = xs[i]
    l([(x, py0 + 170), (x, py0 + 180)], NEGRO, 1.5)
    s.append(f'<polygon points="{x - 8},{py0 + 196} {x + 8},{py0 + 196} {x},{py0 + 181}" fill="#f1c40f" stroke="{NEGRO}" stroke-width="1.2"/>')
    l([(x - 8, py0 + 180), (x + 8, py0 + 180)], NEGRO, 2)
    l([(x, py0 + 196), (x, py0 + 204)], NEGRO, 1.5)
    rect(x - 5, py0 + 204, 10, 22, "#fff", NEGRO, 1.3, 1)
    l([(x, py0 + 226), (x, py0 + 236)], NEGRO, 1.5)
l([(xs[0] - 6, py0 + 236), (xs[1] + 6, py0 + 236)], ROJO, 2)
t(xs[0] - 10, py0 + 240, "+3V3", 10, "end", ROJO, True)
t(xs[2] - 6, py0 + 195, "P2–P7 libres", 10, "start", GRIS, italic=True)
t(xs[2] - 6, py0 + 209, "(se pueden agregar", 10, "start", GRIS, italic=True)
t(xs[2] - 6, py0 + 223, "más LEDs igual)", 10, "start", GRIS, italic=True)
t(1080, py0 + 262, "LED: +3V3 → 330 Ω → LED → Pn (enciende con 0)", 10.5, "middle", NEGRO, True)
t(1080, py0 + 278, "≈ 4 mA por LED (IOL máx. 25 mA por pin)", 9.5, "middle", GRIS)

# PCF8574 #2 (0x21): entradas
xs2 = modulo_pcf(1220, py0, "PCF8574 #2 – entradas", "0x21", "A2 A1 A0 = GND GND 3V3")
for i in range(4):          # P0–P3: pulsador o cable a GND
    boton_v(xs2[i], py0 + 170)
    l([(xs2[i], py0 + 204), (xs2[i], py0 + 214)])
l([(xs2[0], py0 + 214), (xs2[3], py0 + 214)])
gnd((xs2[1] + xs2[2]) / 2, py0 + 214)
t(xs2[4] - 6, py0 + 195, "P4–P7 libres", 10, "start", GRIS, italic=True)
t(1345, py0 + 262, "Entrada: pulsador a GND, o solo un", 10.5, "middle", NEGRO, True)
t(1345, py0 + 278, "cable que se toca a GND (presionado = 0)", 10.5, "middle", NEGRO, True)

# ------------------------------------------------------------------ salidas digitales
OX, OY = 880, 760
rect(OX, OY, 360, 110, "#fdedec", "#f1948a", 1.5, 8)
t(OX + 12, OY + 20, "OUT2 (PB12): LED externo", 13, "start", ROJO, True)
l([(XR, 560), (XR + 20, 560), (XR + 20, OY + 45), (OX + 20, OY + 45)], ROJO)
res_h(OX + 20, OY + 45, "330 Ω", ROJO, 60)
l([(OX + 80, OY + 45), (OX + 110, OY + 45), (OX + 110, OY + 52)], ROJO)
led_v(OX + 110, OY + 52, "#2ecc71")
l([(OX + 110, OY + 68), (OX + 110, OY + 76)])
gnd(OX + 110, OY + 76)
t(OX + 12, OY + 100, "OUT1 (PC13): LED integrado de la placa, activo en bajo", 11, "start", GRIS, italic=True)
l([(XR, 720), (XR + 40, 720)])
gnd(XR + 40, 720)
t(XR + 60, 732, "GND común: módulos PCF8574, osciloscopio y generador", 11, "start", NEGRO, True)

# notas
t(40, 910, "Notas:", 13, "start", NEGRO, True)
notas = [
    "1. Todos los niveles lógicos son de 3,3 V: los PCF8574 se alimentan a 3,3 V (VCC 2,5–6 V según su hoja de datos), así SDA/SCL no superan 3,3 V.",
    "2. Las entradas analógicas aceptan 0–3,3 V. Para validar la FFT sin generador: J1 hacia el cable de PA5 (PWM1), p. ej. 200 Hz al 50 %.",
    "3. El segundo PCF8574 puede ser prestado: lo importante es que tenga otra dirección (A0 = 3V3 → 0x21). El firmware acepta 0x20–0x27 y 0x38–0x3F.",
    "4. PA0 (botón KEY de la placa), PA9/PA10, PA11/PA12 (USB), PA13/PA14 (SWD), PH0/PH1 (cristal 25 MHz) no se usan como E/S de la aplicación.",
]
for i, n in enumerate(notas):
    t(40, 932 + i * 18, n, 11, "start", GRIS)

svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n' + "\n".join(s) + "\n</svg>\n"
Path(__file__).with_name("esquema_conexiones.svg").write_text(svg, encoding="utf-8")
print("esquema_conexiones.svg generado")
