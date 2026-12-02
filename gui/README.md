# GUI – Estación de adquisición y control (STM32F411 Black Pill)

Interfaz gráfica en **Python + PySide6 + pyqtgraph** para la estación del trabajo final.

![FFT](../informe/figs/gui_fft.png)

## Instalación (Windows)

```bat
cd gui
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Requiere Python 3.9 o superior. En Linux/macOS use `source .venv/bin/activate`.

## Ejecución

```bat
python estacion_gui.py
```

1. Conecte la Black Pill por su conector USB-C (cable de datos, no solo de carga).
2. En **Puerto** aparece marcada con ★ (`STM32 Virtual ComPort`, VID 0483 / PID 5740). Pulse **Conectar**.
3. El indicador verde y el texto `ESTACION-BP 1.0 STM32F4 USB` confirman la conexión.

Sin placa puede elegir **DEMO** (dispositivo simulado en Python) para practicar.

## Pestañas

| Pestaña | Funciones |
|---|---|
| **E/S digital y PCF8574** | Escaneo I2C; PCF8574 #1 (0x20, 8 salidas por defecto) y PCF8574 #2 (0x21, 8 entradas; se activa solo si el escaneo lo encuentra); uso de pines configurable (8 salidas, 8 entradas o 4 + 4); escritura por pin o de 8 bits, lectura periódica con indicadores, secuencia de prueba; salidas OUT1 (PC13) y OUT2 (PB12) con ON/OFF/TOGGLE y estado |
| **PWM** | Frecuencia (1 Hz–100 kHz) y ciclo de trabajo (0–100 %) de 2 canales; muestra la frecuencia **real** que devuelve el firmware |
| **ADC en tiempo real** | Envío continuo de 1 o 2 canales con periodo configurable, fs interna del ADC, gráfica V vs t, valores en cuentas y voltios, mín/máx/promedio, exportar CSV |
| **FFT** | Captura de bloque (N = 256…2048, fs fija), ventana Hann/Hamming, eliminación de DC, espectro en dBV o V, Δf y fs/2, frecuencia dominante y amplitud, error frente a la frecuencia esperada, aviso de *aliasing*, comparación con la FFT calculada en el STM32 (CMSIS-DSP), exportar CSV |

Abajo está el **registro** de comandos (→ enviados, ← recibidos, ! errores) y una línea para enviar comandos manuales (`HELP`, `STATUS`…).
**Archivo → Guardar/Cargar configuración** guarda los ajustes en JSON; la última configuración se recuerda al cerrar.

## Estructura

```
gui/
├── estacion_gui.py        punto de entrada
├── requirements.txt
└── estacion/
    ├── enlace.py          hilo lector, cola de comandos pendientes, despacho de líneas
    ├── ventana.py         ventana principal y pestañas
    ├── widgets.py         paneles PCF8574, salidas, PWM, indicador LED
    ├── dsp.py             FFT (ventana, DC, amplitud, pico interpolado, alias)
    └── demo.py            dispositivo simulado con el mismo protocolo
```

## Robustez

- La lectura del puerto se hace en un hilo aparte: la GUI nunca se congela.
- Cada comando queda en una cola de pendientes; si no llega `OK`/`ERR` en el tiempo límite se informa en la barra de estado.
- Las respuestas `ERR <motivo>` se muestran en rojo en el registro y en la barra de estado.
- Si se desconecta el cable, la GUI lo detecta, cierra el puerto y deshabilita los controles.
