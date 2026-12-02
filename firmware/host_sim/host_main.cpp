/*
 * host_main.cpp  (SOLO PARA PRUEBAS EN PC – Linux/macOS)
 *
 * Ejecuta el firmware real (mismos .cpp) en el PC, conectado a un
 * pseudo-terminal. La GUI se conecta a ese puerto como si fuera la placa.
 *
 *   ./estacion_sim            -> imprime el puerto (p. ej. /dev/pts/5) y crea /tmp/ttyESTACION
 *   SIM_F0=440 ./estacion_sim -> frecuencia de la señal de prueba en el canal 0
 *
 * Señal del canal 0 (PA1): 1,65 V + 1,0 V·sen(2π f0 t) + 0,25 V·sen(2π 3f0 t) + ruido
 * Señal del canal 1 (PA4): 1,20 V + 0,20 V·sen(2π 0,2 t)  (variación lenta tipo sensor)
 * PCF 0x20 (salidas/LEDs) y PCF 0x21 (entradas: P0–P3 con un pulsador "presionado"
 * que cambia cada 2 s). SIM_PCF2=0 quita el segundo expansor.
 */
#include "stm32f4xx_hal.h"
#include "app.h"
#include "adc_acq.hpp"
#include "transport.hpp"

#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <ctime>
#include <fcntl.h>
#include <unistd.h>
#include <termios.h>
#include <random>

/* ------------------- estado simulado del hardware ------------------- */
GPIO_TypeDef hostGPIOA, hostGPIOB, hostGPIOC;
TIM_TypeDef hostTIM1, hostTIM2, hostTIM3, hostTIM9, hostTIM10, hostTIM11;
ADC_TypeDef hostADC1;
USART_TypeDef hostUSART2;
CoreDebug_Type hostCoreDebug;
DWT_Type hostDWT;

I2C_HandleTypeDef hi2c1;
ADC_HandleTypeDef hadc1 = {ADC1, 1};
TIM_HandleTypeDef htim1 = {TIM1}, htim2 = {TIM2}, htim3 = {TIM3};
UART_HandleTypeDef huart2 = {USART2, HAL_UART_STATE_READY};

static int ptyFd = -1;
static double f0 = 1000.0;
static uint64_t sampleIdx = 0;
static uint8_t pcfReg[128];
static bool pcfPresent[128];
static std::mt19937 rng(1234);
static std::normal_distribution<double> noise(0.0, 0.004);

static uint32_t t0ms = 0;
static uint32_t nowMs()
{
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint32_t)(ts.tv_sec * 1000ull + ts.tv_nsec / 1000000ull);
}

extern "C" {
uint32_t HAL_GetTick(void) { return nowMs() - t0ms; }
void HAL_GPIO_WritePin(GPIO_TypeDef *p, uint16_t pin, GPIO_PinState s)
{
    if (s) p->ODR |= pin; else p->ODR &= ~pin;
}
HAL_StatusTypeDef HAL_TIM_PWM_Start(TIM_HandleTypeDef *, uint32_t) { return HAL_OK; }
HAL_StatusTypeDef HAL_TIM_PWM_Stop(TIM_HandleTypeDef *, uint32_t) { return HAL_OK; }
HAL_StatusTypeDef HAL_TIM_Base_Start(TIM_HandleTypeDef *h) { h->Instance->CTRL1 |= 1; return HAL_OK; }
HAL_StatusTypeDef HAL_TIM_Base_Start_IT(TIM_HandleTypeDef *h) { h->Instance->CTRL1 |= 1; return HAL_OK; }
void HAL_RCC_GetClockConfig(RCC_ClkInitTypeDef *c, uint32_t *l) { c->APB1CLKDivider = RCC_HCLK_DIV2; c->APB2CLKDivider = RCC_HCLK_DIV1; *l = 3; }
uint32_t HAL_RCC_GetPCLK1Freq(void) { return 48000000u; }
uint32_t HAL_RCC_GetPCLK2Freq(void) { return 96000000u; }

static bool busBloqueado = false;   /* SIM_I2C_BUS=1: SDA/SCL sin pull-ups (bus en bajo) */
HAL_StatusTypeDef HAL_I2C_Init(I2C_HandleTypeDef *) { return HAL_OK; }
HAL_StatusTypeDef HAL_I2C_DeInit(I2C_HandleTypeDef *) { return HAL_OK; }
HAL_StatusTypeDef HAL_I2C_Master_Transmit(I2C_HandleTypeDef *, uint16_t a, uint8_t *d, uint16_t, uint32_t)
{
    if (busBloqueado) return HAL_BUSY;
    a >>= 1;
    if (!pcfPresent[a]) return HAL_ERROR;
    pcfReg[a] = d[0];
    return HAL_OK;
}
HAL_StatusTypeDef HAL_I2C_Master_Receive(I2C_HandleTypeDef *, uint16_t a, uint8_t *d, uint16_t, uint32_t)
{
    if (busBloqueado) return HAL_BUSY;
    a >>= 1;
    if (!pcfPresent[a]) return HAL_ERROR;
    uint8_t v = pcfReg[a];
    /* pulsadores a GND en el expansor de entradas: presionado = 0 */
    if (a == 0x21) v &= (uint8_t)~(1u << ((HAL_GetTick() / 2000u) % 4u));
    d[0] = v;
    return HAL_OK;
}
HAL_StatusTypeDef HAL_I2C_IsDeviceReady(I2C_HandleTypeDef *, uint16_t a, uint32_t, uint32_t)
{
    if (busBloqueado) return HAL_BUSY;
    return pcfPresent[a >> 1] ? HAL_OK : HAL_ERROR;
}

HAL_StatusTypeDef HAL_ADC_ConfigChannel(ADC_HandleTypeDef *h, ADC_ChannelConfTypeDef *s) { h->canal = s->Channel; return HAL_OK; }
HAL_StatusTypeDef HAL_ADC_Start(ADC_HandleTypeDef *) { return HAL_OK; }
HAL_StatusTypeDef HAL_ADC_PollForConversion(ADC_HandleTypeDef *, uint32_t) { return HAL_OK; }
HAL_StatusTypeDef HAL_ADC_Start_DMA(ADC_HandleTypeDef *, uint32_t *, uint32_t) { return HAL_OK; }

static double fsActual()
{
    return 96e6 / ((double)(TIM3->PSC + 1) * (double)(TIM3->ARR + 1));
}
uint32_t HAL_ADC_GetValue(ADC_HandleTypeDef *h)
{
    const double t = (double)sampleIdx / fsActual();
    double v;
    if (h->canal == ADC_CHANNEL_1)
        v = 1.65 + 1.0 * sin(2 * M_PI * f0 * t) + 0.25 * sin(2 * M_PI * 3 * f0 * t) + noise(rng);
    else
        v = 1.20 + 0.20 * sin(2 * M_PI * 0.2 * HAL_GetTick() / 1000.0) + noise(rng);
    long r = lround(v / 3.3 * 4095.0);
    if (r < 0) r = 0;
    if (r > 4095) r = 4095;
    return (uint32_t)r;
}

HAL_StatusTypeDef HAL_UART_Receive_IT(UART_HandleTypeDef *, uint8_t *, uint16_t) { return HAL_OK; }
void HAL_UART_TxCpltCallback(UART_HandleTypeDef *huart);
HAL_StatusTypeDef HAL_UART_Transmit_IT(UART_HandleTypeDef *h, const uint8_t *d, uint16_t n)
{
    size_t off = 0;
    while (off < n) {
        ssize_t w = write(ptyFd, d + off, n - off);
        if (w > 0) off += (size_t)w;
        else usleep(200);
    }
    HAL_UART_TxCpltCallback(h);
    return HAL_OK;
}
}  /* extern "C" */

int main()
{
    if (const char *e = getenv("SIM_F0")) f0 = atof(e);
    pcfPresent[0x20] = pcfPresent[0x21] = true;
    if (const char *e = getenv("SIM_PCF2")) pcfPresent[0x21] = atoi(e) != 0;
    if (const char *e = getenv("SIM_I2C_BUS")) busBloqueado = atoi(e) != 0;
    pcfReg[0x20] = pcfReg[0x21] = 0xFF;
    t0ms = nowMs();

    ptyFd = posix_openpt(O_RDWR | O_NOCTTY);
    grantpt(ptyFd);
    unlockpt(ptyFd);
    const char *slave = ptsname(ptyFd);
    termios tio;
    int sfd = open(slave, O_RDWR | O_NOCTTY);
    tcgetattr(sfd, &tio);
    cfmakeraw(&tio);
    tcsetattr(sfd, TCSANOW, &tio);
    close(sfd);
    unlink("/tmp/ttyESTACION");
    symlink(slave, "/tmp/ttyESTACION");
    fcntl(ptyFd, F_SETFL, O_NONBLOCK);
    printf("Firmware simulado listo en %s (enlace /tmp/ttyESTACION), f0 = %.1f Hz\n", slave, f0);
    fflush(stdout);

    App_Init();
    uint32_t tAnterior = HAL_GetTick();
    double acum = 0.0;
    for (;;) {
        uint8_t buf[256];
        ssize_t n = read(ptyFd, buf, sizeof(buf));
        if (n > 0) transport.onRxBytes(buf, (uint32_t)n);

        /* muestras del ADC que "dispararía" TIM3 en el tiempo transcurrido */
        uint32_t t = HAL_GetTick();
        acum += (t - tAnterior) / 1000.0 * fsActual();
        tAnterior = t;
        while (acum >= 1.0) {
            adcAcq.onTimerTick();
            sampleIdx++;
            acum -= 1.0;
        }

        App_Loop();
        usleep(300);
    }
}
