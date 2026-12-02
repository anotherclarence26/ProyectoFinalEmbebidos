# Estación de adquisición y control con STM32 Black Pill, USB y GUI

Trabajo final de **Sistemas Embebidos** – Universidad Tecnológica de Pereira.
Autor: **Jhon Clarence Ramírez Ortiz** · [informe técnico (PDF)](informe/informe.pdf)
Plataforma: **STM32F411CEU6 Black Pill** · Firmware C++ (STM32CubeIDE + HAL) · GUI Python (PySide6 + pyqtgraph).

![Diagrama de bloques](docs/diagrama_bloques.png)

## Funciones

| Requisito | Implementación |
|---|---|
| USB CDC + protocolo propio | Puerto serie virtual, órdenes ASCII terminadas en `\n`, respuestas `OK`/`ERR`, recepción por callback + búfer circular (no bloqueante) – [protocolo](docs/protocolo.md) |
| PCF8574 por I2C | **Dos PCF8574** en el mismo bus: **0x20 = salidas** (LEDs, activos en bajo) y **0x21 = entradas** (pulsadores o cables a GND). Escritura de 8 bits o por pin, lectura, escaneo I2C, secuencia de prueba; máscara de entradas configurable (`PCF CFG`) para usar un mismo expansor como entradas y salidas |
| ADC | 2 canales (PA1, PA4) muestreados por **TIM3 + DMA** a fs fija configurable (1 Hz–50 kHz); lectura única, envío continuo, gráfica en tiempo real, CSV, mín/máx/promedio |
| FFT | Bloque de N = 64…2048 muestras a fs conocida; ventana Hann/Hamming, sin DC, espectro en Hz (dBV o V), Δf, fs/2, frecuencia dominante, error vs. generador, aviso de aliasing; **FFT también en el STM32 con CMSIS-DSP** |
| 2 salidas digitales | PC13 (LED de la placa) y PB12: ON, OFF, TOGGLE y estado |
| PWM | PWM1 = TIM2_CH1 (PA5), PWM2 = TIM1_CH1 (PA8); frecuencia 1 Hz–100 kHz y ciclo 0–100 %; se reporta la frecuencia real obtenida |
| Bonificaciones | ADC multicanal con DMA · FFT en STM32 con CMSIS-DSP · CSV · 2.º canal PWM · guardado de configuración · interrupciones |

## Estructura del repositorio

```
firmware/
  EstacionBP/          proyecto STM32CubeMX/CubeIDE (.ioc + código)
    Core/Inc, Core/Src   app, usb_cmd, transport, PCF8574, adc_acq, pwm, gpio_out, spectrum
    USB_DEVICE/          CDC (recepción hacia el búfer circular)
  binarios/            EstacionBP.hex / .bin (firmware de la placa ya compilado)
  build_check/         Makefile de verificación con arm-none-eabi-gcc
  host_sim/            firmware compilado en PC + pruebas automáticas del protocolo
gui/                   interfaz gráfica (README, requirements.txt)
docs/                  protocolo, montaje, CubeIDE, esquemas
informe/               informe técnico IEEE (LaTeX + PDF)
datos_laboratorio/     CSV exportados por la GUI en las pruebas con la placa
```

## Inicio rápido

1. **Montaje:** [docs/montaje.md](docs/montaje.md) (esquema, materiales, pines, direcciones I2C).
2. **Firmware:** en STM32CubeIDE, *File → Import → Existing Projects into Workspace* y elegir `firmware/EstacionBP` (incluye Drivers y Middlewares); luego *Build* y *Run* con el ST-Link. Detalles en [docs/cubeide.md](docs/cubeide.md). Respaldo: `firmware/binarios/EstacionBP.hex`.
3. **GUI:** [gui/README.md](gui/README.md): `pip install -r requirements.txt` y `python estacion_gui.py` (en Windows: `py estacion_gui.py`).

## Verificación

- El firmware compila sin advertencias con `arm-none-eabi-gcc 13` (placa: 185 KB de flash y 54 KB de RAM).
- `firmware/host_sim/test_protocolo.py` ejecuta **44 pruebas** del protocolo; todas pasan contra el firmware simulado en el PC. El mismo script sirve para la placa real: `python test_protocolo.py COM7`.

## Créditos y fuentes

- Clase `PCF8574` base: material del curso (autor: arley, 3 nov. 2026), completada en este trabajo.
- Guías del curso: *USB CDC con STM32F411 Black Pill* y *Comunicación UART con STM32 Black Pill*.
- STMicroelectronics: STM32CubeF4 (HAL, USB Device Library), RM0383, UM1734, AN4879.
- ARM CMSIS-DSP (licencia Apache 2.0), funciones `arm_rfft_fast_f32`, `arm_cmplx_mag_f32`, `arm_max_f32`.
- Texas Instruments, *PCF8574 Remote 8-Bit I/O Expander for I2C Bus* (SCPS068). STMicroelectronics, *STM32F411xC/xE datasheet* (DS10314). WeAct Studio MiniSTM32F4x1 (esquema de la Black Pill).
