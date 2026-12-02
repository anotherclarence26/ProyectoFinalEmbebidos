/*
 * app.cpp
 * Objetos de la aplicación y bucle principal (super-loop no bloqueante).
 *
 *   ISR USB/UART ──► RingBuffer RX ──► readLine() ──► CommandProcessor
 *   ISR DMA ADC  ──► AdcAcquisition (último, promedio, bloque)
 *   CommandProcessor ──► RingBuffer TX ──► Transport::poll() ──► PC
 */
#include "app.h"
#include "main.h"
#include "app_config.h"
#include "transport.hpp"
#include "usb_cmd.hpp"
#include "adc_acq.hpp"

extern I2C_HandleTypeDef hi2c1;
extern ADC_HandleTypeDef hadc1;
extern TIM_HandleTypeDef htim1;
extern TIM_HandleTypeDef htim2;
extern TIM_HandleTypeDef htim3;

/* PCF8574 (0x20..0x27) y PCF8574A (0x38..0x3F): un objeto por dirección
 * posible, así cada uno conserva su registro sombra para EscribirPin. */
static PCF8574 pcfs[16] = {
    {hi2c1, 0x20}, {hi2c1, 0x21}, {hi2c1, 0x22}, {hi2c1, 0x23},
    {hi2c1, 0x24}, {hi2c1, 0x25}, {hi2c1, 0x26}, {hi2c1, 0x27},
    {hi2c1, 0x38}, {hi2c1, 0x39}, {hi2c1, 0x3A}, {hi2c1, 0x3B},
    {hi2c1, 0x3C}, {hi2c1, 0x3D}, {hi2c1, 0x3E}, {hi2c1, 0x3F},
};

PCF8574 *App_Pcf(uint8_t dir)
{
    if (dir >= 0x20 && dir <= 0x27) return &pcfs[dir - 0x20];
    if (dir >= 0x38 && dir <= 0x3F) return &pcfs[8 + dir - 0x38];
    return nullptr;
}

/* OUT1 = LED de la placa en PC13 (se enciende con 0), OUT2 = PB12 */
DigitalOutput salidas[OUT_NUM] = {
    DigitalOutput(OUT1_LED_GPIO_Port, OUT1_LED_Pin, true),
    DigitalOutput(OUT2_EXT_GPIO_Port, OUT2_EXT_Pin, false),
};

/* PWM1 = TIM2_CH1 (32 bits) en PA5, PWM2 = TIM1_CH1 (16 bits) en PA8 (segundo canal) */
PwmChannel pwm[PWM_NUM_CANALES] = {
    PwmChannel(htim2, TIM_CHANNEL_1, true),
    PwmChannel(htim1, TIM_CHANNEL_1, false),
};

static char linea[APP_LINE_MAX];

extern "C" void App_Init(void)
{
    transport.begin();

    for (auto &s : salidas) s.off();

    pwm[0].begin(1000.0f, 50.0f);     /* 1 kHz, 50 %  */
    pwm[1].begin(2000.0f, 25.0f);     /* 2 kHz, 25 % */

    /* Expansores: máscara de entradas y 0xFF = LEDs apagados + entradas con pull-up */
    struct { uint8_t dir, mascara; } iniciales[] = {
        {PCF_ADDR_SALIDAS,  PCF_MASCARA_SALIDAS},
        {PCF_ADDR_ENTRADAS, PCF_MASCARA_ENTRADAS},
    };
    for (auto &c : iniciales) {
        PCF8574 *p = App_Pcf(c.dir);
        if (p == nullptr) continue;
        p->setMascaraEntradas(c.mascara);
        if (p->VerificarDireccion()) p->EscribirRegistro(0xFF);
    }

    adcAcq.begin(&hadc1, &htim3);
}

extern "C" void App_Loop(void)
{
    /* 1) comandos recibidos (no bloquea: si no hay línea completa, sigue) */
    if (!cmd.sendingData() && transport.readLine(linea, sizeof(linea))) {
        cmd.handle(linea);
    }
    if (transport.lineTooLong()) {
        transport.print("ERR LINEA_LARGA\n");
    }

    /* 2) tareas periódicas: stream ADC, bloques, FFT, secuencias de prueba */
    cmd.poll();
    for (auto &p : pcfs) p.PasoSecuencia();

    /* 3) vaciar la cola de transmisión */
    transport.poll();
}
