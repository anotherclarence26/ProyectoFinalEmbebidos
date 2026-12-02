"""
Genera docs/montaje_protoboard.svg: montaje en la protoboard vertical del proyecto
(60 filas; mitad izquierda a–e, rieles − y + en el CENTRO, mitad derecha f–j).
También extrae la netlist del dibujo y la verifica.
    python gen_protoboard.py
Cada fila de 5 agujeros (a–e o f–j) es un nodo; los rieles − y + recorren las 60 filas.
"""
from pathlib import Path
import collections
import sys

W, H = 1760, 1560
F = "DejaVu Sans, Arial, sans-serif"
P = 22                          # paso 0,1"
X0, Y0 = 560, 150               # columna a, fila 1
COL = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "-": 6, "+": 7, "f": 9, "g": 10, "h": 11, "i": 12, "j": 13}
BL, BR = X0 - 26, X0 + 13 * P + 26          # bordes de la protoboard
capas = {"fondo": [], "placa": [], "comp": [], "cables": [], "texto": []}
WIRES, PARTS, EXT = [], [], {}               # para la netlist

ROJO, NEGRO, AMAR, VERDE, AZUL, NAR, BLANCO, MORADO, GRIS = (
    "#d62828", "#1b1b1b", "#f4c20d", "#2a9d3c", "#1f6fd1", "#f28c28", "#f2f2f2", "#8e44ad", "#7f8c8d")


def add(c, s):
    capas[c].append(s)


def t(x, y, txt, size=12, anchor="start", color="#222", bold=False, capa="texto"):
    add(capa, f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" text-anchor="{anchor}" '
              f'fill="{color}" font-weight="{"bold" if bold else "normal"}">{txt}</text>')


def etiqueta(x, y, txt, color, anchor="middle", size=11):
    w = 6.6 * len(txt) + 12
    x0 = x - w / 2 if anchor == "middle" else (x if anchor == "start" else x - w)
    add("texto", f'<rect x="{x0}" y="{y - 13}" width="{w}" height="18" rx="4" fill="#fff" stroke="{color}" '
                 f'stroke-width="1.5" opacity="0.96"/>')
    t(x0 + w / 2, y + 1, txt, size, "middle", color, True)


def h(spec):
    """'a25' -> (x, y) del agujero; '-23' / '+24' -> riel."""
    c, r = spec[0], int(spec[1:])
    return (X0 + COL[c] * P, Y0 + (r - 1) * P)


def nodo(spec):
    if spec in EXT:
        return EXT[spec]
    c, r = spec[0], int(spec[1:])
    if not 1 <= r <= 60:
        return "!FUERA " + spec
    if c == "-":
        return "RIEL-"
    if c == "+":
        return "RIEL+"
    return ("L" if c in "abcde" else "R") + str(r)


# ------------------------------------------------------------------ dibujo de cables y componentes
def cable(a, b, color, via=(), ancho=4.5, guion=False):
    WIRES.append((a, b))
    p1 = EXT_XY.get(a) or h(a)
    p2 = EXT_XY.get(b) or h(b)
    pts = [p1] + list(via) + [p2]
    d = "M" + " L".join(f"{x},{y}" for x, y in pts)
    da = ' stroke-dasharray="8,6"' if guion else ""
    add("cables", f'<path d="{d}" fill="none" stroke="#000" stroke-opacity=".3" stroke-width="{ancho + 2.5}" '
                  f'stroke-linecap="round" stroke-linejoin="round"{da}/>')
    add("cables", f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{ancho}" stroke-linecap="round" '
                  f'stroke-linejoin="round"{da}/>')
    for x, y in (p1, p2):
        add("cables", f'<circle cx="{x}" cy="{y}" r="3.8" fill="{color}" stroke="#222"/>')


def resistor(a, b, bandas=("#f28c28", "#f28c28", "#8b4513"), nombre="R", opcional=False):
    if not opcional:
        PARTS.append((nombre, a, b))
    (x1, y1), (x2, y2) = h(a), h(b)
    op = ' opacity="0.55"' if opcional else ""
    add("comp", f'<g{op}><line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#9a9a9a" stroke-width="2.5"/>')
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    add("comp", f'<rect x="{mx - 6.5}" y="{my - 18}" width="13" height="36" rx="6" fill="#e3c99a" stroke="#9b7d4a"/>')
    for i, c in enumerate(list(bandas) + ["#c9a227"]):
        add("comp", f'<rect x="{mx - 6.5}" y="{my - 12 + i * 6 + (3 if i == 3 else 0)}" width="13" height="3.2" fill="{c}"/>')
    add("comp", "</g>")


def led(anodo, catodo, color):
    PARTS.append(("LED", anodo, catodo))
    (xa, ya), (xk, yk) = h(anodo), h(catodo)
    cx, cy = xa - 20, (ya + yk) / 2
    add("comp", f'<line x1="{xa}" y1="{ya}" x2="{cx + 6}" y2="{cy - 4}" stroke="#9a9a9a" stroke-width="2.5"/>')
    add("comp", f'<line x1="{xk}" y1="{yk}" x2="{cx + 6}" y2="{cy + 4}" stroke="#9a9a9a" stroke-width="2.5"/>')
    add("comp", f'<circle cx="{cx}" cy="{cy}" r="11" fill="{color}" stroke="#555" stroke-width="1.5" opacity=".93"/>')
    add("comp", f'<circle cx="{cx - 4}" cy="{cy - 4}" r="3.3" fill="#fff" opacity=".6"/>')
    add("comp", f'<line x1="{cx - 8}" y1="{cy + 8}" x2="{cx + 8}" y2="{cy + 8}" stroke="#555" stroke-width="2.4"/>')
    t(xa + 7, ya + 4, "+", 10, "start", "#c0392b", True, "comp")


def pot(p1, cursor, p2, nombre):
    PARTS.append(("POT", p1, cursor, p2))
    (x1, y1), (_, yc), (_, y2) = h(p1), h(cursor), h(p2)
    add("comp", f'<rect x="{x1 - 52}" y="{y1 - 14}" width="58" height="{y2 - y1 + 28}" rx="6" fill="#2f6fb5" '
                f'stroke="#1d4a7a" stroke-width="2" opacity=".9"/>')
    add("comp", f'<circle cx="{x1 - 26}" cy="{yc}" r="16" fill="#e6e6e6" stroke="#888" stroke-width="2"/>')
    add("comp", f'<line x1="{x1 - 26}" y1="{yc - 13}" x2="{x1 - 26}" y2="{yc + 13}" stroke="#555" stroke-width="3"/>')
    for y in (y1, yc, y2):
        add("comp", f'<circle cx="{x1}" cy="{y}" r="3.2" fill="#c9c9c9"/>')
    t(x1 + 2, y1 - 20, nombre, 10, "middle", "#1d4a7a", True, "comp")


def capacitor(a, b, opcional=True):
    if not opcional:
        PARTS.append(("C", a, b))
    (x1, y1), (x2, y2) = h(a), h(b)
    cx, cy = x1 + 14, (y1 + y2) / 2
    add("comp", f'<line x1="{x1}" y1="{y1}" x2="{cx - 4}" y2="{cy - 3}" stroke="#9a9a9a" stroke-width="2"/>')
    add("comp", f'<line x1="{x2}" y1="{y2}" x2="{cx - 4}" y2="{cy + 3}" stroke="#9a9a9a" stroke-width="2"/>')
    add("comp", f'<ellipse cx="{cx}" cy="{cy}" rx="7" ry="10" fill="#e6a23c" stroke="#9a6a1e" opacity=".45"/>')
    t(cx, cy + 3, "104", 6, "middle", "#5a3d0e", True, "comp")


def boton(a, b):
    """Pulsador de 2 patas: una pata en cada fila (filas distintas = no queda en corto)."""
    PARTS.append(("BTN", a, b))
    (x1, y1), (_, y2) = h(a), h(b)
    add("comp", f'<rect x="{x1 - 15}" y="{y1 - 8}" width="30" height="{y2 - y1 + 16}" rx="3" fill="#2b2b2b" stroke="#000"/>')
    add("comp", f'<circle cx="{x1}" cy="{(y1 + y2) / 2}" r="9" fill="#666" stroke="#111"/>')
    for y in (y1, y2):
        add("comp", f'<circle cx="{x1}" cy="{y}" r="3" fill="#c9c9c9"/>')


# ------------------------------------------------------------------ protoboard
add("fondo", f'<rect width="{W}" height="{H}" fill="#f7f7f4"/>')
t(W / 2, 34, "Montaje en tu protoboard (rieles en el centro) – Estación de adquisición y control", 21, "middle", "#1b2631", True)
t(W / 2, 58, "Black Pill · 2×PCF8574 (0x20 LEDs, 0x21 entradas) · 2 potenciómetros · 4 LEDs · 4 pulsadores de 2 patas · ST-Link V2",
  13, "middle", "#566573")
add("placa", f'<rect x="{BL}" y="{Y0 - 34}" width="{BR - BL}" height="{60 * P + 46}" rx="10" fill="#ecebe4" stroke="#bdbcb4" stroke-width="2"/>')
for cc, col in (("-", AZUL), ("+", ROJO)):
    x = X0 + COL[cc] * P + (-8 if cc == "-" else 8)
    add("placa", f'<line x1="{x}" y1="{Y0 - 8}" x2="{x}" y2="{Y0 + 59 * P + 8}" stroke="{col}" stroke-width="2"/>')
t(X0 + 6 * P, Y0 - 18, "−", 16, "middle", AZUL, True, "placa")
t(X0 + 7 * P, Y0 - 18, "+", 16, "middle", ROJO, True, "placa")
for cname, k in COL.items():
    if cname not in "-+":
        t(X0 + k * P, Y0 - 18, cname, 11, "middle", "#7a7a74", True, "placa")
for r in range(1, 61):
    for cname, k in COL.items():
        x, y = X0 + k * P, Y0 + (r - 1) * P
        add("placa", f'<rect x="{x - 3.5}" y="{y - 3.5}" width="7" height="7" rx="1.3" fill="#3d3d3a"/>')
    if r % 5 == 0 or r == 1:
        t(BL + 12, Y0 + (r - 1) * P + 4, str(r), 9, "middle", "#8a8a84", capa="placa")
        t(BR - 12, Y0 + (r - 1) * P + 4, str(r), 9, "middle", "#8a8a84", capa="placa")

# ------------------------------------------------------------------ Black Pill (USB arriba, filas 1–20)
IZQ = ["B12", "B13", "B14", "B15", "A8", "A9", "A10", "A11", "A12", "A15", "B3", "B4", "B5", "B6", "B7", "B8",
       "B9", "5V", "G", "3V3"]
DER = ["5V", "G", "3V3", "B10", "B2", "B1", "B0", "A7", "A6", "A5", "A4", "A3", "A2", "A1", "A0", "R",
       "C15", "C14", "C13", "VB"]
xl, xr = h("d1")[0], h("g1")[0]
y1, y20 = h("d1")[1], h("d20")[1]
add("comp", f'<rect x="{xl - 14}" y="{y1 - 22}" width="{xr - xl + 28}" height="{y20 - y1 + 44}" rx="8" fill="#11161d" stroke="#000" stroke-width="2"/>')
add("comp", f'<rect x="{(xl + xr) / 2 - 18}" y="{y1 - 46}" width="36" height="30" rx="7" fill="#b8bec6" stroke="#555" stroke-width="2"/>')
t((xl + xr) / 2, y1 - 26, "USB-C", 8, "middle", "#333", True, "comp")
mx, my = (xl + xr) / 2, h("d9")[1]
add("comp", f'<rect x="{mx - 26}" y="{my - 26}" width="52" height="52" fill="#2b2b2b" stroke="#555" transform="rotate(45 {mx} {my})"/>')
t(mx, my - 2, "STM32", 9, "middle", "#ddd", True, "comp")
t(mx, my + 10, "F411", 9, "middle", "#bbb", False, "comp")
for i, lab in enumerate(("BOOT0", "NRST")):
    yy = h("d3")[1] + i * 30
    add("comp", f'<rect x="{mx - 9}" y="{yy - 8}" width="18" height="16" rx="3" fill="#ddd" stroke="#888"/>')
    t(mx + 13, yy + 4, lab, 7, "start", "#ccc", capa="comp")
add("comp", f'<circle cx="{mx}" cy="{h("d17")[1]}" r="5" fill="#3aa0ff"/>')
t(mx, h("d17")[1] + 16, "LED PC13", 7, "middle", "#9fd0ff", capa="comp")
t(mx, h("d13")[1] + 10, "Black Pill", 10, "middle", "#9fb3c8", True, "comp")
BP = {}
for k in range(20):
    for lista, cc, dx, anc in ((IZQ, "d", 11, "start"), (DER, "g", -11, "end")):
        x, y = h(f"{cc}{k + 1}")
        add("comp", f'<rect x="{x - 4.5}" y="{y - 4.5}" width="9" height="9" fill="#d4af37" stroke="#6b5a1e"/>')
        lab = lista[k]
        col = "#ff8a8a" if lab in ("3V3", "5V") else "#9ec5ff" if lab == "G" else "#e8e8e8"
        t(x + dx, y + 3.5, lab, 8, anc, col, True, "comp")
        BP[f"{cc}{k + 1}"] = lab
# cabezal SWD en el extremo opuesto al USB
SWD_LAB = ["3V3", "DIO", "CLK", "GND"]
EXT_XY = {}
for k, lab in enumerate(SWD_LAB):
    x = mx - 33 + k * 22
    y = y20 + 16
    add("comp", f'<rect x="{x - 4.5}" y="{y - 4.5}" width="9" height="9" fill="#d4af37" stroke="#6b5a1e"/>')
    t(x, y - 9, lab, 6.5, "middle", "#e8e8e8", True, "comp")
    EXT["SWD." + lab] = "BP.SWD." + lab
    EXT_XY["SWD." + lab] = (x, y)

# ------------------------------------------------------------------ elementos externos (módulos y ST-Link)
def modulo(x0, y0, nombre, sub):
    pins = ["VCC", "GND", "SDA", "SCL", "P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7"]
    add("comp", f'<rect x="{x0}" y="{y0}" width="210" height="{len(pins) * 22 + 36}" rx="8" fill="#1f5fa8" stroke="#123d6e" stroke-width="2"/>')
    add("comp", f'<rect x="{x0 + 40}" y="{y0 + 90}" width="70" height="90" rx="3" fill="#222"/>')
    t(x0 + 75, y0 + 140, "PCF8574", 10, "middle", "#eee", True, "comp")
    t(x0 + 10, y0 + 20, nombre, 12, "start", "#fff", True, "comp")
    t(x0 + 10, y0 + 36, sub, 9.5, "start", "#dbe8f7", False, "comp")
    for k, lab in enumerate(pins):
        x, y = x0 + 210, y0 + 52 + k * 22
        add("comp", f'<rect x="{x - 6}" y="{y - 5}" width="12" height="10" fill="#d4af37" stroke="#6b5a1e"/>')
        t(x - 12, y + 4, lab, 9, "end", "#fff", True, "comp")
        EXT[f"{nombre[:4]}.{lab}"] = f"{nombre[:4]}.{lab}"
        EXT_XY[f"{nombre[:4]}.{lab}"] = (x + 6, y)


modulo(60, 250, "PCF1 (#1)", "A2 A1 A0 = GND GND GND → 0x20")
modulo(60, 880, "PCF2 (#2)", "A2 A1 A0 = GND GND 3V3 → 0x21")

stx, sty = 1380, 300
add("comp", f'<rect x="{stx}" y="{sty}" width="200" height="120" rx="10" fill="#c0392b" stroke="#7b241c" stroke-width="2"/>')
t(stx + 100, sty + 70, "ST-Link V2", 14, "middle", "#fff", True, "comp")
t(stx + 100, sty + 90, "al PC por USB", 10, "middle", "#fde2df", False, "comp")
STL = {"4 SWDIO": 0, "2 SWCLK": 1, "6 GND": 2, "7 3.3V": 3}
for lab, k in STL.items():
    x, y = stx, sty + 20 + k * 24
    add("comp", f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" fill="#d4af37" stroke="#6b5a1e"/>')
    t(x + 10, y + 4, lab, 9, "start", "#fff", True, "comp")
    EXT["STL." + lab] = "STLINK." + lab
    EXT_XY["STL." + lab] = (x - 5, y)

# ------------------------------------------------------------------ alimentación (solo filas ≥ 23: las 21–22 quedan libres bajo el SWD)
lane_l = lambda k: BL - 14 - k * 11          # carriles a la izquierda de la protoboard
lane_r = lambda k: BR + 14 + k * 11          # carriles a la derecha
cable("a19", "-23", NEGRO, via=[(lane_l(0), h("a19")[1]), (lane_l(0), h("-23")[1])])
cable("a20", "+24", ROJO, via=[(lane_l(1), h("a20")[1]), (lane_l(1), h("+24")[1])])

# ------------------------------------------------------------------ OUT2 (PB12): R 330 → LED verde → GND  (izquierda, filas 25–29)
cable("a1", "a25", BLANCO, via=[(lane_l(2), h("a1")[1]), (lane_l(2), h("a25")[1])])
resistor("c25", "c28")
led("d28", "d29", "#27c93f")
cable("e29", "-29", NEGRO)
etiqueta(X0 - 70, h("a27")[1] + 4, "OUT2 PB12", "#555")

# ------------------------------------------------------------------ LEDs del PCF8574 #1 (0x20): +3V3 → 330 Ω → LED → P0/P1
for (r0, pin) in ((33, "P0"), (40, "P1")):
    cable(f"+{r0}", f"e{r0}", ROJO, ancho=3.5)
    resistor(f"c{r0}", f"c{r0 + 3}")
    led(f"b{r0 + 3}", f"b{r0 + 4}", "#ffd21f")
etiqueta(X0 - 70, h("a35")[1] + 4, "0x20 P0", "#b7950b")
etiqueta(X0 - 70, h("a42")[1] + 4, "0x20 P1", "#b7950b")

# ------------------------------------------------------------------ pulsadores de 2 patas del PCF8574 #2 (0x21): Pn → pulsador → GND
BOTONES = [(46, "P0"), (50, "P1"), (54, "P2"), (58, "P3")]
for r0, pin in BOTONES:
    boton(f"c{r0}", f"c{r0 + 2}")
    cable(f"e{r0 + 2}", f"-{r0 + 2}", NEGRO, ancho=3.5)

# ------------------------------------------------------------------ cables de los módulos
def a_modulo(ext, hole, color, k, ancho=3.5):
    """del pin del módulo a un carril vertical k y luego horizontal hasta el agujero"""
    xe, ye = EXT_XY[ext]
    xh, yh = h(hole)
    xl_ = 300 + k * 13
    cable(ext, hole, color, via=[(xl_, ye), (xl_, yh)], ancho=ancho)


a_modulo("PCF1.VCC", "+38", ROJO, 0)
a_modulo("PCF1.GND", "-31", NEGRO, 1)
a_modulo("PCF1.SDA", "a15", VERDE, 2)
a_modulo("PCF1.SCL", "a14", AMAR, 3)
a_modulo("PCF1.P0", "a37", BLANCO, 4)
a_modulo("PCF1.P1", "a44", BLANCO, 5)
a_modulo("PCF2.VCC", "+39", ROJO, 6)
a_modulo("PCF2.GND", "-45", NEGRO, 7)
a_modulo("PCF2.SDA", "b15", VERDE, 8)
a_modulo("PCF2.SCL", "b14", AMAR, 9)
for k, (r0, pin) in enumerate(BOTONES):
    a_modulo(f"PCF2.{pin}", f"a{r0}", MORADO, 10 + k)

# ------------------------------------------------------------------ derecha: potenciómetros (PA1, PA4) y PWM1 (PA5)
for (r0, pa, nombre, k) in ((25, "j14", "POT 1 → PA1", 0), (30, "j11", "POT 2 → PA4", 1)):
    pot(f"h{r0}", f"h{r0 + 1}", f"h{r0 + 2}", nombre)
    cable(f"f{r0}", f"+{r0}", ROJO, ancho=3.5)
    cable(f"f{r0 + 2}", f"-{r0 + 2}", NEGRO, ancho=3.5)
    capacitor(f"i{r0 + 1}", f"i{r0 + 2}")
    cable(f"j{r0 + 1}", pa, AZUL, via=[(lane_r(k), h(f"j{r0 + 1}")[1]), (lane_r(k), h(pa)[1])])
cable("j10", "j35", NAR, via=[(lane_r(2), h("j10")[1]), (lane_r(2), h("j35")[1])])
resistor("g35", "g38")
led("h38", "h39", "#ff3b3b")
cable("f39", "-39", NEGRO, ancho=3.5)
etiqueta(BR + 70, h("j37")[1] + 4, "PWM1 PA5 + sonda CH1", NAR, "start")
etiqueta(BR + 70, h("j26")[1] + 4, "cursor POT 1 → PA1", AZUL, "start")
etiqueta(BR + 70, h("j31")[1] + 4, "cursor POT 2 → PA4", AZUL, "start")
# prueba de FFT (opcional): 1 kΩ entre PA5 y PA1
resistor("i10", "i14", bandas=("#8b4513", "#000000", "#d62828"), opcional=True)
etiqueta(BR + 70, h("j12")[1] + 4, "1 kΩ (solo prueba FFT)", "#7f8c8d", "start", 10)
# PWM2: punta de prueba en PA8
etiqueta(X0 - 70, h("a5")[1] + 4, "PA8 = PWM2 → sonda CH2", NAR, "end")
etiqueta(X0 - 70, h("a14")[1] + 4, "PB6 SCL", "#b7950b", "end")
etiqueta(X0 - 70, h("a15")[1] + 20, "PB7 SDA", VERDE, "end")

# ------------------------------------------------------------------ ST-Link y USB
ys = EXT_XY["SWD.3V3"][1]
for k, (sw, st, col) in enumerate((("SWD.DIO", "STL.4 SWDIO", "#f1c40f"), ("SWD.CLK", "STL.2 SWCLK", "#16a085"),
                                    ("SWD.GND", "STL.6 GND", NEGRO))):
    xs_, _ = EXT_XY[sw]
    xv = 1130 + k * 14
    cable(sw, st, col, via=[(xs_, ys + 18 + k * 8), (xv, ys + 18 + k * 8), (xv, EXT_XY[st][1])], ancho=3.5)
xs_, _ = EXT_XY["SWD.3V3"]
cable("SWD.3V3", "STL.7 3.3V", ROJO, via=[(xs_, ys + 42), (1172, ys + 42), (1172, EXT_XY["STL.7 3.3V"][1])], ancho=2.5, guion=True)
etiqueta(1480, sty + 140, "3.3V (pin 7): solo si programa sin el USB", ROJO)
add("comp", f'<rect x="{mx - 85}" y="70" width="170" height="40" rx="8" fill="#ecf0f1" stroke="#7f8c8d" stroke-width="2"/>')
t(mx, 88, "PC – USB CDC (COMx)", 11, "middle", "#2c3e50", True, "comp")
t(mx, 103, "cable USB-C de datos", 9, "middle", "#566573", False, "comp")
add("cables", f'<line x1="{mx}" y1="110" x2="{mx}" y2="{y1 - 46}" stroke="#555" stroke-width="7"/>')

# ------------------------------------------------------------------ tabla y notas (derecha)
tx, ty = 1200, 560
add("texto", f'<rect x="{tx}" y="{ty}" width="530" height="745" rx="10" fill="#fff" stroke="#d0d3d4"/>')
t(tx + 16, ty + 28, "Conexiones (fila de la protoboard)", 15, "start", "#1b2631", True)
filas = [
    ("Black Pill", "filas 1–20, USB arriba; pines izq. en a–e, der. en f–j", "#11161d"),
    ("G (fila 19 izq.)", "riel − (fila 23)", NEGRO),
    ("3V3 (fila 20 izq.)", "riel + (fila 24)", ROJO),
    ("PB6 / PB7 (filas 14/15 izq.)", "SCL / SDA de los dos módulos", VERDE),
    ("Módulos VCC / GND", "riel + / riel − (¡a 3,3 V!)", ROJO),
    ("PB12 (fila 1 izq.)", "fila 25 → 330 Ω → LED verde → riel −", "#555"),
    ("PCF #1 P0 / P1", "cátodo de LED amarillo (filas 37 / 44);", "#b7950b"),
    ("", "ánodo → 330 Ω → riel + (filas 33 / 40)", "#fff"),
    ("PCF #2 P0–P3", "pulsadores filas 46, 50, 54, 58;", MORADO),
    ("", "otra pata (48, 52, 56, 60) → riel −", "#fff"),
    ("PA1 (fila 14 der.)", "cursor POT 1 (fila 26)", AZUL),
    ("PA4 (fila 11 der.)", "cursor POT 2 (fila 31)", AZUL),
    ("POT 1 / POT 2", "extremos: riel + y riel −", AZUL),
    ("PA5 (fila 10 der.)", "fila 35 → 330 Ω → LED rojo → riel −", NAR),
    ("PA8 (fila 5 izq.)", "solo sonda CH2 del osciloscopio", NAR),
    ("PC13", "LED azul de la placa (sin conexión)", "#3aa0ff"),
    ("100 nF (opcional)", "filas 26–27 y 31–32 col. i: filtro, se puede omitir", "#e6a23c"),
    ("1 kΩ (opcional)", "PA5↔PA1 para la FFT; quite el cable del POT 1", "#7f8c8d"),
    ("SWD: DIO, CLK, GND", "ST-Link pin 4 SWDIO, 2 SWCLK, 6 GND", "#c0392b"),
]
for k, (a, b, col) in enumerate(filas):
    y = ty + 58 + k * 26
    if a:
        add("texto", f'<rect x="{tx + 16}" y="{y - 11}" width="13" height="13" rx="3" fill="{col}"/>')
    t(tx + 36, y, a, 11, "start", "#1b2631", True)
    t(tx + 228, y, b, 11, "start", "#34495e")
notas = [
    ("Importante en esta protoboard:", "#c0392b", True),
    ("• Cada fila a–e es un nodo y cada fila f–j es otro; los rieles − y + son verticales.", "#34495e", False),
    ("• Pulsadores de 2 patas: cada pata en una FILA distinta (aquí 46 y 48).", "#34495e", False),
    ("• Deje libres las filas 21–22 del riel: ahí queda el cabezal SWD.", "#34495e", False),
    ("• Las filas de pines de la Black Pill están a 15,24 mm (6 agujeros):", "#34495e", False),
    ("  métala en las columnas donde entre (izq. a–e, der. f–j); si no entra,", "#34495e", False),
    ("  déjela fuera y lleve cada pin a la misma fila con cable hembra–macho.", "#34495e", False),
    ("• Confirme los nombres de los pines con la serigrafía de su placa.", "#34495e", False),
    ("• Si el riel está partido a la mitad (fila 30), únalo con un puente.", "#34495e", False),
]
for k, (txt, col, b) in enumerate(notas):
    t(tx + 16, ty + 58 + len(filas) * 26 + 14 + k * 19, txt, 11, "start", col, b)

# ================================================================== VERIFICACIÓN DE LA NETLIST
par = {}


def f(a):
    par.setdefault(a, a)
    while par[a] != a:
        par[a] = par[par[a]]
        a = par[a]
    return a


def u(a, b):
    par[f(a)] = f(b)


errores = []
uso = collections.Counter()
for hole, lab in BP.items():
    u(nodo(hole), "BP." + lab)
    uso[hole] += 1
u("BP.SWD.3V3", "BP.3V3")
u("BP.SWD.GND", "BP.G")
for a, b in WIRES:
    na, nb = nodo(a), nodo(b)
    for s_, n in ((a, na), (b, nb)):
        if n.startswith("!"):
            errores.append(n)
        if s_ not in EXT:
            uso[s_] += 1
    if not ("STL.7 3.3V" in (a, b)):          # el 3.3V del ST-Link NO se conecta
        u(na, nb)
for k, (typ, *legs) in enumerate(PARTS):
    for j, lg in enumerate(legs):
        u(f"{typ}{k}.{j}", nodo(lg))
        uso[lg] += 1
dobles = sorted(hh for hh, n in uso.items() if n > 1)
# agujeros de riel bajo el cabezal SWD
riel_sw = [hh for hh in uso if hh[0] in "-+" and int(hh[1:]) in (21, 22)]

chk = []
def exp(d, c): chk.append((d, bool(c)))
same = lambda a, b: f(a) == f(b)
GND, V33 = "BP.G", "BP.3V3"
exp("ningún agujero con dos elementos", not dobles)
exp("filas 21–22 de los rieles libres", not riel_sw)
exp("3V3 y GND separados", not same(GND, V33))
exp("5V sin usar", all(not same("BP.5V", x) for x in (GND, V33, "RIEL+", "RIEL-")))
exp("riel + = 3V3", same("RIEL+", V33)); exp("riel − = GND", same("RIEL-", GND))
for m in ("PCF1", "PCF2"):
    exp(f"{m} VCC a 3V3", same(f"{m}.VCC", V33)); exp(f"{m} GND a GND", same(f"{m}.GND", GND))
    exp(f"{m} SDA a PB7", same(f"{m}.SDA", "BP.B7")); exp(f"{m} SCL a PB6", same(f"{m}.SCL", "BP.B6"))
exp("SDA ≠ SCL", not same("BP.B6", "BP.B7"))
idx = {k: p for k, p in enumerate(PARTS)}
def pn(k, j): return f(f"{PARTS[k][0]}{k}.{j}")
leds = [k for k, p in idx.items() if p[0] == "LED"]
res = [k for k, p in idx.items() if p[0] == "R"]
def fuente_led(k):
    an = pn(k, 0)
    for r in res:
        if an in (pn(r, 0), pn(r, 1)):
            return pn(r, 1) if pn(r, 0) == an else pn(r, 0)
    return None
esperado = {"BP.B12": GND, "BP.A5": GND, V33: None}
for k in leds:
    src, cat = fuente_led(k), pn(k, 1)
    exp(f"LED{k} con resistencia en serie", src is not None)
    if src == f("BP.B12") or src == f("BP.A5"):
        exp(f"LED{k} cátodo a GND", cat == f(GND))
    elif src == f(V33):
        exp(f"LED{k} cátodo a un pin del PCF #1", cat in (f("PCF1.P0"), f("PCF1.P1")))
    else:
        exp(f"LED{k} con fuente válida", False)
exp("PB12 maneja un LED", any(fuente_led(k) == f("BP.B12") for k in leds))
exp("PA5 maneja un LED", any(fuente_led(k) == f("BP.A5") for k in leds))
exp("PCF1 P0 y P1 con LED distinto", f("PCF1.P0") != f("PCF1.P1"))
pots = [k for k, p in idx.items() if p[0] == "POT"]
for k, pa in zip(pots, ("BP.A1", "BP.A4")):
    exp(f"POT{k} extremos a 3V3 y GND", {pn(k, 0), pn(k, 2)} == {f(V33), f(GND)})
    exp(f"POT{k} cursor a {pa}", pn(k, 1) == f(pa))
caps = [k for k, p in idx.items() if p[0] == "C"]
for k in caps:
    exp(f"C{k} entre una entrada analógica y GND", {pn(k, 0), pn(k, 1)} in ({f("BP.A1"), f(GND)}, {f("BP.A4"), f(GND)}))
btns = [k for k, p in idx.items() if p[0] == "BTN"]
for k, (_, pin) in zip(btns, BOTONES):
    exp(f"pulsador {pin}: una pata a PCF2.{pin}, la otra a GND", {pn(k, 0), pn(k, 1)} == {f(f"PCF2.{pin}"), f(GND)})
for sig in ["BP.A1", "BP.A4", "BP.A5", "BP.B12", "BP.B6", "BP.B7", "BP.A8"] + [f"PCF{m}.P{i}" for m in (1, 2) for i in range(4)]:
    exp(f"{sig} sin corto a 3V3/GND", not same(sig, V33) and not same(sig, GND))
exp("ST-Link SWDIO", same("STLINK.4 SWDIO", "BP.SWD.DIO")); exp("ST-Link SWCLK", same("STLINK.2 SWCLK", "BP.SWD.CLK"))
exp("ST-Link GND", same("STLINK.6 GND", GND)); exp("ST-Link 3.3V NO conectado", not same("STLINK.7 3.3V", V33))
grupos = collections.defaultdict(set)
for lab in set(BP.values()):
    grupos[f("BP." + lab)].add(lab)
exp("ningún par de pines de la Black Pill unidos", all(len(g) == 1 for g in grupos.values()))

mal = [d for d, c in chk if not c]
for e in errores:
    print("ERROR:", e)
if dobles:
    print("Agujeros repetidos:", dobles)
print(f"Verificaciones: {len(chk) - len(mal)}/{len(chk)} correctas")
for d in mal:
    print("  FALLA:", d)

s = []
for capa in ("fondo", "placa", "comp", "cables", "texto"):
    s += capas[capa]
svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n' + "\n".join(s) + "\n</svg>\n"
Path(__file__).with_name("montaje_protoboard.svg").write_text(svg, encoding="utf-8")
print("montaje_protoboard.svg generado")
sys.exit(1 if (mal or errores) else 0)
