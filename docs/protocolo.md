# Protocolo de comandos – Estación BP

- Transporte: USB CDC (puerto serie virtual; la velocidad configurada en el PC es indiferente).
  Alternativa (opcional, compilando con `APP_TRANSPORT_UART`): USART2 (PA2 TX, PA3 RX) a **115200 8N1** con un adaptador USB-TTL de 3,3 V.
- Formato: texto ASCII, **una orden por línea terminada en `\n`** (`\r` se ignora). Mayúsculas o minúsculas.
- Números: decimales (`1000`, `12.5`) o hexadecimales con `0x` (`0x20`, `0xA5`).
- Longitud máxima de línea: 95 caracteres (si se excede → `ERR LINEA_LARGA`).
- Cada orden recibe **exactamente una** respuesta inmediata: `OK ...` o `ERR <motivo>`, en el mismo orden en que se enviaron.
- Mensajes asíncronos (no son respuestas): `ADC ...`, `DATA ...`, `FFT ...`, `EVT ...`.

## Órdenes

| Función | Orden | Respuesta | Notas |
|---|---|---|---|
| Ping | `PING` | `OK PONG` | prueba de enlace |
| Identificación | `ID` | `OK ESTACION-BP 1.0 STM32F4 USB` | `UART` si se compila con transporte UART |
| Ayuda | `HELP` | `OK PING\|ID\|...` | lista resumida |
| Estado | `STATUS` | `OK FS 1000.000 STREAM OFF 0 100 OUT OFF OFF PWM1 1000.000 50.00 ON PWM2 2000.000 25.00 ON` | |
| Escaneo I2C | `I2C SCAN` | `OK 0x20 0x21` / `OK NONE` | direcciones 0x08–0x77 |
| Escribir PCF | `PCF WR 0x20 0x05` | `OK` | 8 bits; si hay pines configurados como entrada se fuerzan a 1 |
| Leer PCF | `PCF RD 0x21` | `OK 0xFE` | estado real de los 8 pines (P0 presionado → bit 0 = 0) |
| Escribir un pin | `PCF PIN 0x20 3 0` | `OK 0xF7` | devuelve el nuevo valor del registro |
| Leer un pin | `PCF GET 0x21 0` | `OK 1` | |
| Máscara de entradas | `PCF CFG 0x20 0xF0` · `PCF CFG 0x20` | `OK 0xF0` | bits en 1 = entradas; por defecto 0x20 → `0x00` (8 salidas) y 0x21 → `0xFF` (8 entradas) |
| Secuencia de prueba | `PCF TEST 0x20` | `OK` | recorre los LEDs (no bloqueante, 250 ms/paso) |
| Salida digital | `OUT 1 ON` · `OUT 2 OFF` · `OUT 1 TOGGLE` | `OK 1 ON` | estado lógico resultante |
| Consultar salida | `OUT 2 ?` · `OUT STATUS` | `OK 2 OFF` · `OK 1 ON 2 OFF` | |
| PWM | `PWM 1 FREQ 1000 DUTY 50` | `OK 1 FREQ 1000.000 DUTY 50.00 ON` | se puede enviar solo `FREQ`, solo `DUTY`, `ON`/`OFF` |
| Consultar PWM | `PWM 2 ?` | `OK 2 FREQ 2000.000 DUTY 25.00 ON` | frecuencia **real** obtenida |
| ADC una lectura | `ADC RD 0` · `ADC RD ALL` | `OK 2048 1.650` · `OK 2048 1.650 1000 0.806` | cuentas y voltios |
| fs del ADC | `ADC FS 2000` | `OK 2000.000` | 1 Hz – 50 kHz (TIM3) |
| ADC continuo | `ADC STREAM 0 100` · `ADC STREAM ALL 20` | `OK` y luego periódico `ADC 0 2048 1.650 12345` | canal, cuentas, V, t en ms; valor = promedio de las muestras del periodo |
| Detener | `ADC STOP` | `OK` | |
| Bloque para FFT | `ADC BLOCK 0 512 10000` | `OK BLOCK` y luego `DATA 512 10000.000 0 v1 v2 ... v512` | N potencia de 2 (64–2048), valores en cuentas |
| FFT en el STM32 | `FFT 0 1024 10000` | `OK FFT` y luego `FFT 0 1024 10000.000 9.7656 999.581 0.9013 5000.000 41230` | canal, N, fs, Δf, f pico, amplitud (V), fs/2, ciclos de CPU |
| Error | orden inválida | `ERR <motivo>` | el firmware sigue funcionando |

## Códigos de error

| Respuesta | Causa |
|---|---|
| `ERR CMD_DESCONOCIDO` | primera palabra no reconocida |
| `ERR ARGS` | número o forma de argumentos incorrecta |
| `ERR DIRECCION` | la dirección no es de un PCF8574 (0x20–0x27) ni PCF8574A (0x38–0x3F) |
| `ERR VALOR` | valor fuera de 0x00–0xFF |
| `ERR I2C_NACK 0x22` | el bus está bien pero nadie respondió en esa dirección (dirección equivocada o expansor apagado) |
| `ERR I2C_BUS` | bus I2C bloqueado (SDA/SCL en bajo: sin pull-ups, sin dispositivos o cortocircuito); se reinicia el periférico al instante |
| `ERR CANAL` | canal de ADC distinto de 0/1 (o `ALL` donde se permite) |
| `ERR RANGO_FS` · `ERR RANGO_MS` | fs fuera de 1–50 000 Hz · periodo fuera de 1–60 000 ms |
| `ERR N_POT2` | N no es potencia de 2 o está fuera de 64–2048 |
| `ERR RANGO_FREQ` · `ERR RANGO_DUTY` | PWM fuera de 1 Hz–100 kHz · 0–100 % |
| `ERR OCUPADO` | ya hay una captura de bloque/FFT en curso |
| `ERR LINEA_LARGA` | la línea superó 95 caracteres (se descarta completa) |
| `EVT TIMEOUT_ADC` | (asíncrono) la captura no terminó a tiempo |

## Ejemplo de sesión

```
→ PING
← OK PONG
→ I2C SCAN
← OK 0x20 0x21
→ PCF WR 0x20 0x0A
← OK
→ PCF RD 0x21
← OK 0xFD
→ PWM 1 FREQ 2500 DUTY 25
← OK 1 FREQ 2500.000 DUTY 25.00 ON
→ ADC BLOCK 0 1024 10000
← OK BLOCK
← DATA 1024 10000.000 0 2048 2655 3060 ...
→ HOLA
← ERR CMD_DESCONOCIDO
```

## Recepción no bloqueante en el firmware

1. La ISR de USB (`CDC_Receive_FS`) o de UART (`HAL_UART_RxCpltCallback`) solo copia los bytes a un **búfer circular** de 1024 B y rearma la recepción.
2. En el `while(1)`, `Transport::readLine()` arma la línea hasta `\n` sin esperar; si no hay línea completa, retorna de inmediato.
3. `CommandProcessor::handle()` separa tokens y ejecuta la orden. Las respuestas se escriben en un **búfer circular de transmisión** de 16 KB.
4. `Transport::poll()` envía la cola en bloques de hasta 1000 B cuando el endpoint USB está libre (`TxState == 0`); si está ocupado, reintenta en la siguiente vuelta. Nunca hay esperas activas.
