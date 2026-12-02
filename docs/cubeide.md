# Firmware: STM32CubeMX + STM32CubeIDE

El proyecto está en `firmware/EstacionBP/`. Contiene el `.ioc` con toda la configuración
y el código de la aplicación (módulos C++). Los drivers HAL y el middleware USB **no** se
versionan: CubeMX los genera a partir del `.ioc`.

> Desde STM32CubeIDE 2.0 el configurador ya no viene integrado: el `.ioc` se abre con
> **STM32CubeMX** (independiente) y el proyecto se compila en **STM32CubeIDE**.

## 1. Generar el código (STM32CubeMX)

1. Copie la carpeta `firmware/EstacionBP` a su workspace (p. ej. `C:\Users\<usuario>\STM32CubeIDE\workspace_2.2.0\EstacionBP`).
2. Abra `EstacionBP.ioc` con STM32CubeMX. Si pregunta por migrar a una versión más nueva del paquete F4, acepte (**Migrate**).
3. Revise que la configuración sea la esperada (ver tabla abajo).
4. **Project Manager → Project:** Toolchain/IDE = **STM32CubeIDE**, marcado *Generate Under Root*.
5. **GENERATE CODE**. CubeMX conserva todo lo que esté entre `/* USER CODE BEGIN */ ... /* USER CODE END */`
   (las llamadas `App_Init()` / `App_Loop()` en `main.c` y la recepción en `usbd_cdc_if.c`),
   y no toca los archivos propios (`app.cpp`, `usb_cmd.cpp`, `PCF8574.cpp`, `cmsis_dsp/…`).

| Bloque | Configuración en el `.ioc` |
|---|---|
| RCC | HSE = Crystal/Ceramic Resonator (25 MHz) |
| Reloj | PLLM 25, PLLN 192, PLLP 2, PLLQ 4 → SYSCLK 96 MHz, APB1 /2 (48 MHz), APB2 /1 (96 MHz), USB 48 MHz |
| SYS | Debug = Serial Wire, Timebase = SysTick |
| USB_OTG_FS | Device_Only, interrupción global habilitada |
| USB_DEVICE | Communication Device Class (Virtual Port Com) |
| ADC1 | IN1 (PA1) rango 1 e IN4 (PA4) rango 2, 56 ciclos; Scan **Enable**; Continuous **Disable**; External Trigger = **Timer 3 Trigger Out event**, flanco de subida; DMA Continuous Requests **Enable**; EOC al final de la secuencia; prescaler /4 |
| DMA | ADC1 → DMA2 Stream0, Peripheral→Memory, **Circular**, Half Word/Half Word, prioridad alta |
| TIM3 | Clock interno, PSC 95, ARR 999 (1 kHz), **Trigger Event Selection = Update Event** |
| TIM2 | CH1 PWM Generation (PA5), PSC 0, ARR 95999, Pulse 48000, auto-reload preload |
| TIM1 | CH1 PWM Generation (PA8), PSC 95, ARR 19999, Pulse 1500, auto-reload preload (el firmware lo reprograma a 2 kHz / 25 % al iniciar) |
| I2C1 | Standard mode 100 kHz, PB6 SCL / PB7 SDA |
| USART2 | Asíncrono 115200 8N1 (PA2/PA3), interrupción global habilitada (transporte UART opcional; no se usa con USB) |
| GPIO | PC13 salida, nivel inicial alto, etiqueta `OUT1_LED`; PB12 salida, etiqueta `OUT2_EXT` |
| Etiquetas | PA1 `ADC_POT`, PA4 `ADC_SENSOR`, PA5 `PWM1`, PA8 `PWM2` |
| NVIC | OTG_FS prioridad 0, DMA2 Stream0 prioridad 1, USART2 prioridad 2 |
| Project Manager | Heap 0x1000, Stack 0x1000 |

## 2. Importar y compilar (STM32CubeIDE)

1. **File → Import → General → Existing Projects into Workspace** → seleccione la carpeta `EstacionBP` → Finish.
2. Clic derecho en el proyecto → **Convert to C++** (necesario para compilar los `.cpp`).
3. **Project → Build Project** (martillo). Debe terminar sin errores; uso aproximado: 185 KB de flash y 54 KB de RAM.

No hace falta activar `-u _printf_float`: el firmware formatea los números decimales con su propia función (`fmt.hpp`).

### Elegir USB o UART

En `Core/Inc/app_config.h`:

```c
#define APP_TRANSPORT  APP_TRANSPORT_USB    // placa real (por defecto)
// #define APP_TRANSPORT  APP_TRANSPORT_UART // USART2 PA2/PA3 con adaptador USB-TTL
```

## 3. Grabar la placa

**Con ST-Link:** conecte SWDIO, SWCLK, GND y 3V3 → **Run → Debug As → STM32 C/C++ Application** (o *Run*).

**Por USB (DFU), sin ST-Link:**
1. Mantenga **BOOT0**, pulse y suelte **NRST**, suelte BOOT0 (la placa entra en el cargador DFU).
2. Abra **STM32CubeProgrammer** → USB → Connect.
3. Abra `Debug/EstacionBP.elf` (o el respaldo precompilado `firmware/binarios/EstacionBP.hex`) → **Download**.
4. Pulse NRST para arrancar la aplicación.

Después de grabar, el PC debe mostrar un nuevo puerto COM "STM32 Virtual ComPort" (Windows 10/11 no necesita driver).

## 4. Problemas frecuentes

| Síntoma | Revisión |
|---|---|
| No aparece el puerto COM | cable de datos; HSE de 25 MHz (no 8 MHz); USB a 48 MHz; la placa sigue en DFU (BOOT0) |
| El puerto aparece pero no responde | ¿otra aplicación tiene el puerto abierto? Envíe `PING` desde la GUI |
| `undefined reference to App_Init` | el proyecto no se convirtió a C++ |
| `I2C SCAN` → `OK NONE` | SDA/SCL cruzados, faltan pull-ups, PCF8574 sin alimentación, puentes A0–A2 |
| Error al compilar `arm_math.h` | los archivos de `Core/Src/cmsis_dsp` y `Core/Inc/dsp` deben estar en el proyecto |

## 5. Compilación de verificación sin CubeIDE (opcional)

`firmware/build_check/Makefile` compila el mismo código con `arm-none-eabi-gcc` contra el
paquete STM32CubeF4 (`make board`). Se usó para verificar que el firmware
compila sin advertencias.

`firmware/host_sim/` compila los módulos de la aplicación en el PC con un HAL simulado y
expone un puerto serie virtual; `test_protocolo.py` ejecuta 44 pruebas automáticas del
protocolo (también sirven contra la placa real: `python test_protocolo.py COM7`).
