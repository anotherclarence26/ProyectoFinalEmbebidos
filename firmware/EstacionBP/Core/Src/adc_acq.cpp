/*
 * adc_acq.cpp  (módulo adc_acq)
 */
#include "adc_acq.hpp"
#include "pwm.hpp"      /* PwmChannel::timerClock() */
#include <math.h>

AdcAcquisition adcAcq;

void AdcAcquisition::begin(ADC_HandleTypeDef *adc, TIM_HandleTypeDef *tim)
{
    hadc = adc;
    htim = tim;
    setFs(ADC_FS_DEFAULT_HZ);
#if APP_ADC_USE_DMA
    /* DMA circular: nunca se detiene; cada disparo de TIM3 convierte IN1 e IN4 */
    HAL_ADC_Start_DMA(hadc, (uint32_t *)dmaBuf, sizeof(dmaBuf) / sizeof(dmaBuf[0]));
    HAL_TIM_Base_Start(htim);
#else
    HAL_TIM_Base_Start_IT(htim);
#endif
}

bool AdcAcquisition::setFs(float hz)
{
    if (!(hz >= ADC_FS_MIN_HZ && hz <= ADC_FS_MAX_HZ)) return false;
    const uint32_t ftim = PwmChannel::timerClock(htim->Instance);
    const double ticks = (double)ftim / (double)hz;
    uint32_t psc = (uint32_t)ceil(ticks / 65536.0);
    if (psc > 0) psc -= 1;
    uint32_t arr = (uint32_t)lround(ticks / (double)(psc + 1u)) - 1u;
    if (arr > 65535u) arr = 65535u;

    const bool cambia = (htim->Instance->PSC != psc) || (htim->Instance->ARR != arr);
    __HAL_TIM_DISABLE(htim);
    __HAL_TIM_SET_PRESCALER(htim, psc);
    __HAL_TIM_SET_AUTORELOAD(htim, arr);
    __HAL_TIM_SET_COUNTER(htim, 0);
    htim->Instance->EGR = TIM_EGR_UG;          /* aplica PSC/ARR ya */
    __HAL_TIM_CLEAR_FLAG(htim, TIM_FLAG_UPDATE);
    /* La mitad del búfer DMA que se está llenando aún contiene muestras tomadas con la
     * fs anterior: si la fs cambia, se descarta una mitad completa (+2) antes del bloque. */
    descartar = cambia ? (uint16_t)(ADC_DMA_PARES + 2u) : (uint16_t)2u;
    fsReal = (float)((double)ftim / ((double)(psc + 1u) * (double)(arr + 1u)));
    __HAL_TIM_ENABLE(htim);
    return true;
}

bool AdcAcquisition::takeAverage(uint8_t ch, uint16_t &prom)
{
    if (ch >= ADC_NUM_CANALES) return false;
    __disable_irq();
    uint32_t s = suma[ch], c = cuenta[ch];
    suma[ch] = 0;
    cuenta[ch] = 0;
    __enable_irq();
    if (c == 0) { prom = ultimo[ch]; return false; }
    prom = (uint16_t)((s + c / 2u) / c);
    return true;
}

bool AdcAcquisition::startBlock(uint8_t ch, uint16_t n)
{
    if (ch >= ADC_NUM_CANALES || n < ADC_BLOCK_MIN || n > ADC_BLOCK_MAX) return false;
    if (estadoBloque == Bloque::Capturando) return false;
    __disable_irq();
    chBloque = ch;
    nBloque = n;
    idxBloque = 0;
    if (descartar < 2u) descartar = 2u;
    estadoBloque = Bloque::Capturando;
    __enable_irq();
    return true;
}

/* Se ejecuta en contexto de interrupción: debe ser corto. */
void AdcAcquisition::pushPair(uint16_t a, uint16_t b)
{
    ultimo[0] = a;
    ultimo[1] = b;
    suma[0] += a; cuenta[0]++;
    suma[1] += b; cuenta[1]++;
    if (estadoBloque == Bloque::Capturando) {
        if (descartar) { descartar--; return; }
        bloque[idxBloque++] = (chBloque == 0) ? a : b;
        if (idxBloque >= nBloque) estadoBloque = Bloque::Listo;
    }
}

void AdcAcquisition::onDmaHalf()
{
    for (uint32_t i = 0; i < ADC_DMA_PARES; i++) pushPair(dmaBuf[2 * i], dmaBuf[2 * i + 1]);
}

void AdcAcquisition::onDmaFull()
{
    const uint32_t off = 2u * ADC_DMA_PARES;
    for (uint32_t i = 0; i < ADC_DMA_PARES; i++) pushPair(dmaBuf[off + 2 * i], dmaBuf[off + 2 * i + 1]);
}

/* Simulador de pruebas en PC (sin DMA): conversión por software en la ISR de TIM3. */
void AdcAcquisition::onTimerTick()
{
#if !APP_ADC_USE_DMA
    uint16_t v[2] = {0, 0};
    static const uint32_t canales[2] = {ADC_CHANNEL_1, ADC_CHANNEL_4};
    ADC_ChannelConfTypeDef s = {};
    s.Rank = 1;
    s.SamplingTime = ADC_SAMPLETIME_56CYCLES;
    for (int i = 0; i < 2; i++) {
        s.Channel = canales[i];
        HAL_ADC_ConfigChannel(hadc, &s);
        HAL_ADC_Start(hadc);
        if (HAL_ADC_PollForConversion(hadc, 1) == HAL_OK) v[i] = (uint16_t)HAL_ADC_GetValue(hadc);
    }
    pushPair(v[0], v[1]);
#endif
}

/* ---------------- Callbacks HAL ---------------- */
extern "C" void HAL_ADC_ConvHalfCpltCallback(ADC_HandleTypeDef *hadc)
{
    if (hadc->Instance == ADC1) adcAcq.onDmaHalf();
}

extern "C" void HAL_ADC_ConvCpltCallback(ADC_HandleTypeDef *hadc)
{
    if (hadc->Instance == ADC1) adcAcq.onDmaFull();
}

#if !APP_ADC_USE_DMA
extern "C" void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *htim)
{
    if (htim->Instance == TIM3) adcAcq.onTimerTick();
}
#endif
