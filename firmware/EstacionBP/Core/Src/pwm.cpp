/*
 * pwm.cpp  (módulo pwm)
 */
#include "pwm.hpp"
#include "app_config.h"
#include <math.h>

/* Reloj real del temporizador: si el prescaler del bus APB es distinto
 * de 1, el reloj de los temporizadores es el doble de PCLK (RM0383 §6.2). */
uint32_t PwmChannel::timerClock(TIM_TypeDef *tim)
{
    RCC_ClkInitTypeDef clk;
    uint32_t latency;
    HAL_RCC_GetClockConfig(&clk, &latency);
    bool apb2 = (tim == TIM1)
#ifdef TIM8
        || (tim == TIM8)
#endif
        || (tim == TIM9) || (tim == TIM10) || (tim == TIM11);
    if (apb2) {
        uint32_t p = HAL_RCC_GetPCLK2Freq();
        return (clk.APB2CLKDivider == RCC_HCLK_DIV1) ? p : 2u * p;
    }
    uint32_t p = HAL_RCC_GetPCLK1Freq();
    return (clk.APB1CLKDivider == RCC_HCLK_DIV1) ? p : 2u * p;
}

void PwmChannel::begin(float frecHz, float duty)
{
    dutyPct = duty;
    setFrequency(frecHz);
    enable(true);
}

bool PwmChannel::setFrequency(float hz)
{
    if (!(hz >= PWM_FREQ_MIN_HZ && hz <= PWM_FREQ_MAX_HZ)) return false;
    const uint32_t ftim = timerClock(htim.Instance);
    const double ticks = (double)ftim / (double)hz;            /* (PSC+1)(ARR+1) */
    const double arrMax = timer32 ? 4294967295.0 : 65535.0;
    uint32_t psc = (uint32_t)ceil(ticks / (arrMax + 1.0)) ;
    if (psc > 0) psc -= 1;                                    /* PSC mínimo */
    if (psc > 65535u) psc = 65535u;
    double arrD = ticks / (double)(psc + 1u) - 1.0;
    if (arrD < 1.0) arrD = 1.0;
    if (arrD > arrMax) arrD = arrMax;
    uint32_t arr = (uint32_t)lround(arrD);

    pscActual = psc;
    arrActual = arr;
    __HAL_TIM_SET_PRESCALER(&htim, psc);
    __HAL_TIM_SET_AUTORELOAD(&htim, arr);
    if (__HAL_TIM_GET_COUNTER(&htim) > arr) __HAL_TIM_SET_COUNTER(&htim, 0);
    applyDuty();
    htim.Instance->EGR = TIM_EGR_UG;      /* carga inmediata de PSC/ARR */
    frecReal = (float)((double)ftim / ((double)(psc + 1u) * (double)(arr + 1u)));
    return true;
}

bool PwmChannel::setDuty(float pct)
{
    if (!(pct >= 0.0f && pct <= 100.0f)) return false;
    dutyPct = pct;
    applyDuty();
    return true;
}

void PwmChannel::applyDuty()
{
    /* CCR = ARR+1 produce 100 % (salida siempre en alto en modo PWM1) */
    double ccr = (double)dutyPct / 100.0 * ((double)arrActual + 1.0);
    __HAL_TIM_SET_COMPARE(&htim, canal, (uint32_t)lround(ccr));
}

void PwmChannel::enable(bool en)
{
    if (en && !activo) {
        HAL_TIM_PWM_Start(&htim, canal);   /* en TIM1 también activa MOE */
    } else if (!en && activo) {
        HAL_TIM_PWM_Stop(&htim, canal);
    }
    activo = en;
}
