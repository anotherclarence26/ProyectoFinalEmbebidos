/*
 * app_config.h
 *
 * Configuración global de la Estación de adquisición y control
 * (Trabajo final de Sistemas Embebidos – STM32F411 Black Pill).
 *
 * Cambia APP_TRANSPORT para elegir el canal de comandos:
 *   APP_TRANSPORT_USB  -> USB CDC (puerto serie virtual, placa real)
 *   APP_TRANSPORT_UART -> USART2 PA2/PA3 a 115200 8N1 (adaptador USB-TTL; también lo usa
 *                         el simulador de pruebas en PC de firmware/host_sim)
 */
#ifndef APP_CONFIG_H
#define APP_CONFIG_H

#define APP_TRANSPORT_USB   1
#define APP_TRANSPORT_UART  2

#ifndef APP_TRANSPORT
#define APP_TRANSPORT       APP_TRANSPORT_USB
#endif

/* 1 = ADC disparado por TIM3 + DMA circular (placa real).
 * 0 = ADC leído en la interrupción de TIM3 (solo el simulador de pruebas en PC). */
#ifndef APP_ADC_USE_DMA
#define APP_ADC_USE_DMA     1
#endif

/* 1 = incluir FFT en el STM32 con CMSIS-DSP (comando FFT). */
#ifndef APP_USE_CMSIS_DSP
#define APP_USE_CMSIS_DSP   1
#endif

#define APP_NOMBRE          "ESTACION-BP"
#define APP_VERSION         "1.0"

/* ---------------- Comunicación ---------------- */
#define APP_RX_RING_SIZE    1024u   /* bytes recibidos pendientes de procesar     */
#define APP_TX_RING_SIZE    16384u  /* bytes pendientes de enviar al PC           */
#define APP_LINE_MAX        96u     /* longitud máxima de un comando              */
#define APP_TX_CHUNK        1000u   /* bytes por llamada a CDC_Transmit_FS        */

/* ---------------- I2C / PCF8574 ---------------- */
/* Dos PCF8574, como sugiere la guía:
 *   0x20 (A2A1A0 = 000) -> salidas: LEDs activos en bajo        (máscara 0x00)
 *   0x21 (A2A1A0 = 001) -> entradas: pulsadores o cables a GND  (máscara 0xFF)
 * La máscara se cambia con "PCF CFG <dir> <máscara>" (bit en 1 = entrada); así un
 * solo expansor también puede usarse como 4 salidas + 4 entradas (0xF0).
 * El firmware atiende cualquier PCF8574 (0x20–0x27) o PCF8574A (0x38–0x3F).   */
#define PCF_ADDR_SALIDAS    0x20u
#define PCF_MASCARA_SALIDAS 0x00u   /* 8 salidas */
#define PCF_ADDR_ENTRADAS   0x21u
#define PCF_MASCARA_ENTRADAS 0xFFu  /* 8 entradas */
#define PCF_MAX_DISP        8u
#define I2C_TIMEOUT_MS      10u

/* ---------------- ADC ---------------- */
#define ADC_NUM_CANALES     2u      /* canal 0 = PA1 (IN1), canal 1 = PA4 (IN4)   */
#define ADC_VREF            3.3f
#define ADC_FULL_SCALE      4095.0f
#define ADC_FS_DEFAULT_HZ   1000.0f
#define ADC_FS_MIN_HZ       1.0f
#ifndef ADC_FS_MAX_HZ
#if APP_ADC_USE_DMA
#define ADC_FS_MAX_HZ       50000.0f
#else
#define ADC_FS_MAX_HZ       5000.0f     /* sin DMA la ISR de TIM3 limita la velocidad */
#endif
#endif
#define ADC_DMA_PARES       128u    /* pares (ch0,ch1) por mitad de búfer DMA      */
#define ADC_BLOCK_MIN       64u
#define ADC_BLOCK_MAX       2048u
#define ADC_STREAM_MIN_MS   1u
#define ADC_STREAM_MAX_MS   60000u

/* ---------------- PWM ---------------- */
#define PWM_NUM_CANALES     2u      /* PWM1 = TIM2_CH1 (PA5), PWM2 = TIM1_CH1 (PA8) */
#define PWM_FREQ_MIN_HZ     1.0f
#define PWM_FREQ_MAX_HZ     100000.0f

/* ---------------- Salidas digitales ---------------- */
#define OUT_NUM             2u      /* OUT1 = PC13 (LED placa, activo bajo), OUT2 = PB12 */

#endif /* APP_CONFIG_H */
