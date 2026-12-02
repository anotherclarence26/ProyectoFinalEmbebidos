"""Genera docs/diagrama_bloques.svg (arquitectura hardware + firmware)."""
from pathlib import Path

W, H = 1200, 620
F = "DejaVu Sans, Arial, sans-serif"
s = [f'<rect width="{W}" height="{H}" fill="#fff"/>',
     '<defs><marker id="a" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto-start-reverse">'
     '<path d="M0,0 L10,4 L0,8 z" fill="#333"/></marker></defs>']


def box(x, y, w, h, titulo, sub="", fill="#eef4fb", stroke="#2c6aa0", ts=13):
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    s.append(f'<text x="{x + w / 2}" y="{y + (h / 2 if not sub else h / 2 - 6)}" font-family="{F}" font-size="{ts}" '
             f'font-weight="bold" text-anchor="middle" fill="#1b2631">{titulo}</text>')
    if sub:
        for i, ln in enumerate(sub.split("|")):
            s.append(f'<text x="{x + w / 2}" y="{y + h / 2 + 12 + 13 * i}" font-family="{F}" font-size="10.5" '
                     f'text-anchor="middle" fill="#555">{ln}</text>')


def arrow(x1, y1, x2, y2, txt="", both=False, color="#333", dy=-6, dx=0, anchor="middle"):
    mk = ' marker-start="url(#a)"' if both else ""
    s.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2" marker-end="url(#a)"{mk}/>')
    if txt:
        s.append(f'<text x="{(x1 + x2) / 2 + dx}" y="{(y1 + y2) / 2 + dy}" font-family="{F}" font-size="10.5" '
                 f'text-anchor="{anchor}" fill="{color}">{txt}</text>')


def area(x, y, w, h, titulo, color):
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="none" stroke="{color}" '
             f'stroke-width="2" stroke-dasharray="8,5"/>')
    s.append(f'<text x="{x + 12}" y="{y + 20}" font-family="{F}" font-size="13" font-weight="bold" fill="{color}">{titulo}</text>')


area(15, 40, 240, 540, "PC (Python)", "#7d3c98")
box(35, 80, 200, 60, "GUI PySide6", "pestañas PCF · PWM · ADC · FFT", "#f5eef8", "#7d3c98")
box(35, 180, 200, 60, "Enlace serie", "hilo lector · cola de pendientes", "#f5eef8", "#7d3c98")
box(35, 280, 200, 60, "pyqtgraph", "V vs t en tiempo real", "#f5eef8", "#7d3c98")
box(35, 380, 200, 60, "NumPy FFT", "Hann · sin DC · pico · Δf", "#f5eef8", "#7d3c98")
box(35, 480, 200, 60, "CSV / JSON", "datos · configuración · log", "#f5eef8", "#7d3c98")
for y in (140, 240, 340, 440):
    arrow(135, y + 2, 135, y + 38, both=True)

area(290, 40, 640, 540, "STM32F411 Black Pill – firmware C++ (super-loop no bloqueante)", "#1f618d")
box(310, 80, 170, 60, "USB OTG FS", "CDC (COM virtual)|ISR → CDC_Receive_FS", "#eaf2f8", "#1f618d")
box(310, 180, 170, 60, "Transport", "ring buffers RX/TX|readLine() · poll()", "#eaf2f8", "#1f618d")
box(310, 280, 170, 60, "CommandProcessor", "parser ASCII · OK/ERR|stream · DATA · FFT", "#eaf2f8", "#1f618d", 12)
box(520, 80, 190, 70, "PCF8574 (clase)", "I2C1 100 kHz · 0x20 y 0x21|EscribirPin con registro sombra", "#e9f7ef", "#1e8449")
box(520, 170, 190, 70, "AdcAcquisition", "ADC1 scan IN1/IN4|TIM3 TRGO + DMA2 circular", "#fef5e7", "#ca6f1e")
box(520, 260, 190, 70, "PwmChannel ×2", "TIM2_CH1 (32 b) · TIM1_CH1|PSC/ARR/CCR calculados", "#f4ecf7", "#7d3c98")
box(520, 350, 190, 70, "DigitalOutput ×2", "PC13 (activo bajo) · PB12", "#fdedec", "#c0392b")
box(520, 440, 190, 70, "Spectrum", "CMSIS-DSP arm_rfft_fast_f32|Hann · pico interpolado", "#fef9e7", "#b7950b")
box(310, 400, 170, 110, "main.c (CubeMX)", "HAL_Init · reloj 96 MHz|MX_xxx_Init()|App_Init() / App_Loop()", "#f2f3f4", "#566573")
arrow(395, 142, 395, 178, "bytes", True, dy=4, dx=8, anchor="start")
arrow(395, 242, 395, 278, "líneas", True, dy=4, dx=8, anchor="start")
for y in (115, 205, 295, 385, 475):
    arrow(480, 310, 518, y)
arrow(395, 398, 395, 342, "App_Loop()", False, "#566573", dy=4, dx=8, anchor="start")

arrow(237, 210, 308, 112, "USB 2.0 FS", True, "#333", -2, -26, "end")

area(960, 40, 225, 540, "Hardware externo", "#1e8449")
box(975, 80, 195, 130, "2×PCF8574", "0x20: LEDs (activos en bajo)|0x21: pulsadores a GND|máscaras 0x00 / 0xFF", "#e9f7ef", "#1e8449")
box(975, 225, 195, 60, "Potenciómetro 1 / PWM", "PA1 · 0–3,3 V", "#fef5e7", "#ca6f1e", 11.5)
box(975, 295, 195, 50, "Potenciómetro 2", "PA4", "#fef5e7", "#ca6f1e")
box(975, 360, 195, 50, "LED / osciloscopio", "PA5 – PWM1", "#f4ecf7", "#7d3c98")
box(975, 420, 195, 50, "Osciloscopio", "PA5 / PA8 – PWM1 y PWM2", "#f4ecf7", "#7d3c98")
box(975, 480, 195, 60, "LED placa · LED externo", "PC13 · PB12", "#fdedec", "#c0392b")
arrow(710, 115, 975, 145, "SDA/SCL (pull-ups del módulo)", True, "#1e8449", -6)
arrow(975, 270, 710, 205, "analógico", False, "#ca6f1e", 14)
arrow(710, 295, 975, 410, "PWM", False, "#7d3c98", -4)
arrow(710, 385, 975, 505, "GPIO", False, "#c0392b", 14)

s.append(f'<text x="{W / 2}" y="24" font-family="{F}" font-size="18" font-weight="bold" text-anchor="middle" '
         f'fill="#1b2631">Diagrama de bloques del sistema</text>')
svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n' + "\n".join(s) + "\n</svg>\n"
Path(__file__).with_name("diagrama_bloques.svg").write_text(svg, encoding="utf-8")
print("diagrama_bloques.svg generado")
