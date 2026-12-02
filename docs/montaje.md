# Montaje físico

![Montaje en protoboard](montaje_protoboard.png)

Protoboard vertical de 60 filas con los rieles − y + en el centro. `python gen_protoboard.py` regenera el dibujo y verifica su netlist (56 comprobaciones).

Esquema eléctrico: ![Esquema de conexiones](esquema_conexiones.png)

## Lista de materiales (mínima, solo lo que pide la guía)

| Cant. | Componente | Uso |
|---|---|---|
| 1 | STM32F411CEU6 **Black Pill** (WeAct v3.x, HSE 25 MHz) | controlador |
| 1 | Cable USB-C **de datos** | USB CDC con el PC (y alimentación) |
| 1 | ST-Link V2 | programar el firmware |
| 2 | **Módulo PCF8574** | #1 en 0x20 = salidas · #2 en 0x21 = entradas (puede ser prestado) |
| 4 | LED de 3 o 5 mm | 2 en P0–P1 del PCF #1, 1 en PWM1 (PA5), 1 en OUT2 (PB12) |
| 4 | Resistencia 330 Ω | una por LED |
| 2 | Potenciómetro 10 kΩ | canal 0 (PA1) y canal 1 (PA4) del ADC |
| 2 | Condensador 100 nF (104) | filtro en las entradas analógicas (recomendado) |
| 1 | Resistencia 1 kΩ | protección al llevar PWM1 o el generador a PA1 para la prueba de FFT |
| 4 | Pulsadores de 2 patas | entradas del PCF #2 (cada pata en una fila distinta); se pueden reemplazar por un cable que se toca a GND |
| – | Protoboard y cables dupont | |
| – | Osciloscopio (laboratorio) | ver PWM1 y PWM2; generador de funciones opcional |

No se necesitan resistencias de pull-up para I2C (los módulos ya las traen), ni servo, ni sensor, ni relé.

## Asignación de pines del STM32F411CEU6

| Pin | Función | Periférico (AF) | Conectar a |
|---|---|---|---|
| PA1 | ADC canal 0 | ADC1_IN1 (analógico) | cursor del potenciómetro 1 + 100 nF a GND; o PA5/generador por 1 kΩ (prueba de FFT) |
| PA4 | ADC canal 1 | ADC1_IN4 (analógico) | cursor del potenciómetro 2 + 100 nF a GND |
| PA5 | PWM1 | TIM2_CH1 (AF1) | 330 Ω → LED → GND, sonda CH1 del osciloscopio |
| PA8 | PWM2 | TIM1_CH1 (AF1) | sonda CH2 del osciloscopio (sin componentes) |
| PB6 | SCL | I2C1 (AF4, open-drain) | SCL de los dos módulos |
| PB7 | SDA | I2C1 (AF4, open-drain) | SDA de los dos módulos |
| PB12 | OUT2 | GPIO salida | 330 Ω → LED → GND |
| PC13 | OUT1 | GPIO salida | LED azul de la placa (activo en bajo, ya conectado) |
| PA11 / PA12 | USB D− / D+ | USB OTG FS (AF10) | conector USB-C de la placa |
| PA13 / PA14 | SWDIO / SWCLK | depuración | ST-Link |
| 3V3 / GND | alimentación | | módulos PCF8574, potenciómetros, LEDs |

## Conexión de los dos PCF8574

| Pin del módulo | Módulo #1 (salidas) | Módulo #2 (entradas) |
|---|---|---|
| VCC / GND | 3V3 / GND | 3V3 / GND |
| SDA / SCL | PB7 / PB6 | PB7 / PB6 (en paralelo con el #1) |
| A2 A1 A0 | GND GND GND → **0x20** | GND GND **3V3** → **0x21** |
| P0, P1 | cátodo de un LED; ánodo → 330 Ω → 3V3 | pulsador (o cable) a GND |
| P2, P3 | libres (se pueden agregar más LEDs igual) | pulsador (o cable) a GND |
| P4–P7 | libres | libres (quedan en 1) |
| INT | sin conectar | sin conectar |

La dirección de 7 bits es `0100 A2 A1 A0`. Los dos módulos **deben tener direcciones distintas**; en la mayoría de módulos basta mover el puente o jumper A0 del segundo a VCC. Si los puentes quedan en otra combinación, **I2C SCAN** en la GUI muestra la dirección real (0x20–0x27, o 0x38–0x3F si es un PCF8574A) y se elige en el selector "Dirección".

### Por qué un expansor de salidas y otro de entradas

El PCF8574 no tiene registro de dirección: cada pin es **cuasi-bidireccional**. Escribir un 0 lo pone en bajo con un transistor fuerte; escribir un 1 lo deja en alto con una fuente de corriente débil que un pulsador a GND puede vencer.

- **Módulo 0x20 (salidas):** se escribe 0 para encender el LED (configuración *sink*). Máscara de entradas `0x00`.
- **Módulo 0x21 (entradas):** sus pines se mantienen en 1; al tocar GND la lectura da 0. Máscara `0xFF`, así ninguna escritura accidental puede dejar una entrada en bajo.

El firmware aplica la máscara con OR en cada escritura (`valor_escrito = valor | máscara`). Se cambia con `PCF CFG <dir> <máscara>` o con el selector "Uso de los pines" de la GUI; por ejemplo, `0xF0` convierte un solo expansor en 4 salidas + 4 entradas.

## Niveles lógicos y precauciones (según las hojas de datos)

1. **Todo a 3,3 V.** El STM32F411 trabaja de 1,7 a 3,6 V y el PCF8574 de 2,5 a 6 V. Alimentando los módulos desde el pin 3V3, SDA, SCL y los pines nunca superan 3,3 V.
2. **Corriente de los LEDs.** El PCF8574 admite hasta 25 mA por pin en bajo. Con 330 Ω cada LED toma ≈ (3,3 − 2,0)/330 ≈ 4 mA.
3. **Entradas sin resistencia externa:** basta la fuente de corriente interna del PCF8574.
4. **Entradas analógicas de 0 a 3,3 V.** PA1 y PA4 en modo analógico **no** toleran 5 V. El PWM de PA5 ya es de 0–3,3 V, por eso sirve como señal de prueba para la FFT sin generador.
5. GND común entre placa, módulos y osciloscopio.
6. No use PA0 (botón KEY), PA9/PA10, PH0/PH1 (cristal) ni PA11/PA12 (USB) para otras cosas.

## Validación de la FFT sin generador

Con un cable de PA5 (PWM1) a PA1 a través de 1 kΩ (quitando el cursor del potenciómetro 1 de PA1):

| Ajuste | Resultado esperado |
|---|---|
| PWM1 200 Hz, 50 %; FFT N = 1024, fs = 5000 Hz | pico en ≈ 200 Hz (Δf = 4,88 Hz); fundamental de la onda cuadrada ≈ (2/π)·3,3 ≈ 2,10 V; armónicos impares en 600, 1000 Hz… |
| PWM1 3000 Hz, fs = 5000 Hz | *aliasing*: el pico aparece en 5000 − 3000 = 2000 Hz |

Si hay generador de funciones, se usa en su lugar (offset 1,65 V, ≤ 2 Vpp, por la misma resistencia de 1 kΩ).

## Secuencia de prueba sugerida (por etapas)

1. Solo la Black Pill con el USB → la GUI conecta, `PING`, OUT1 enciende el LED azul.
2. LED en PB12 → OUT2 ON/OFF/TOGGLE.
3. Módulo #1 (0x20) → `I2C SCAN` muestra `0x20`; probar los LEDs P0–P1 y la secuencia de prueba.
4. Módulo #2 (0x21) → `I2C SCAN` muestra `0x20 0x21`; activar "Leer cada 300 ms" y tocar GND con P0–P3.
5. Potenciómetros → pestaña ADC, envío continuo de los dos canales.
6. LED y osciloscopio en PA5 → PWM1; osciloscopio en PA8 → PWM2.
7. Puente PA5 → PA1 → pestaña FFT (tabla anterior).
